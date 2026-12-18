"""Mapper from DCAT-AP RDF graphs (e.g. CKAN ``ckanext-dcat`` output) to ARC RO-Crate JSON-LD.

Field access goes through StableGraph / ResourceView; ARC assembly stays here.
Nothing RDI-specific is hardcoded: catalog / RDI provenance is added by the middleware
API from its ``known_rdis`` registry, so the same mapper serves any DCAT-AP RDI.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from typing import override

from arctrl import (  # type: ignore[import-untyped]
    ARC,
    ArcAssay,
    ArcInvestigation,
    ArcStudy,
    ArcTable,
    Comment,
    CompositeCell,
    CompositeHeader,
    IOType,
    OntologyAnnotation,
    Person,
)
from arctrl.py.Core.ontology_source_reference import OntologySourceReference  # type: ignore[import-untyped]
from arctrl.py.license import License  # type: ignore[import-untyped]
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS
from rdflib.term import Node

from middleware.payload.arc_dates import date_modified_comment
from middleware.payload.geo import WktError, wkt_bounding_box
from middleware.payload.harvested_arc import HarvestedArc
from middleware.payload.iso_dates import iso_date
from middleware.payload.keyword_comments import add_keyword_comments
from middleware.payload.linked_data_mapper.linked_data_mapper import LinkedDataMapper, MappingContext
from middleware.payload.linked_data_mapper.stable_graph import ResourceView, StableGraph
from middleware.payload.mapper_config import DEFAULT_SPATIAL_EXTENT_MAX_CHARS, MapperConfig, MapperType
from middleware.payload.person_contacts import (
    add_contact,
    add_creator_organization,
    require_nonempty_person_given_names,
)
from middleware.payload.person_names import split_display_name
from middleware.payload.placeholders import PlaceholderConfig

DCAT = Namespace("http://www.w3.org/ns/dcat#")
FOAF = Namespace("http://xmlns.com/foaf/0.1/")
GSP = Namespace("http://www.opengis.net/ont/geosparql#")
LOCN = Namespace("http://www.w3.org/ns/locn#")
VCARD = Namespace("http://www.w3.org/2006/vcard/ns#")

logger = logging.getLogger(__name__)

_SPATIAL_EXTENT_PLACEHOLDER = "Geographic extent provided by the source RDI (see the RDI record)."

# ckanext-dcat carries some CKAN fields (e.g. "maintainer") through unparsed:
# the RDF literal value is CKAN's own raw JSON string, not a plain display
# name. Recognized keys are unwrapped into "Name <email>"; anything else is
# used verbatim.
_ORG_NAME_KEYS = ("maintainer_name", "author_name", "name")
_ORG_EMAIL_KEYS = ("maintainer_email", "author_email", "email")


def _http_iri(iri: str | None) -> str | None:
    """Return ``iri`` only when it is an http(s) URL."""
    return iri if iri and iri.lower().startswith(("http://", "https://")) else None


def _present(values: Iterable[str | None]) -> list[str]:
    """Drop ``None``/empty entries from an optional-string iterable."""
    return [v for v in values if v]


@LinkedDataMapper.register(MapperType.ckanext_dcat)
class CkanextDcatMapper(LinkedDataMapper):
    """Maps a DCAT-AP RDF graph (one ``dcat:Dataset`` per call) to ARC objects.

    RDF reads use the ``StableGraph`` passed into ``_map_graph`` (via a per-call
    ``_CkanextDcatRun``); DCAT-AP ARC policy stays here.
    """

    def __init__(
        self,
        placeholders: PlaceholderConfig,
        spatial_extent_max_chars: int = DEFAULT_SPATIAL_EXTENT_MAX_CHARS,
    ) -> None:
        """Create a mapper with the RDI's placeholders and Spatial Extent WKT length cap."""
        super().__init__(placeholders)
        self._spatial_extent_max_chars = spatial_extent_max_chars

    @classmethod
    @override
    def from_config(cls, config: MapperConfig, *, resource_base_url: str | None = None) -> CkanextDcatMapper:
        """Construct a mapper from repository mapper configuration."""
        _ = resource_base_url  # DCAT-AP subjects are already absolute IRIs; unused here.
        return cls(
            config.placeholders,
            spatial_extent_max_chars=config.spatial_extent_max_chars,
        )

    @override
    def _map_graph(self, graph: Graph, context: MappingContext, stable: StableGraph) -> list[HarvestedArc]:
        """Map an RDF graph to harvested ARCs with composition counts.

        Yields one HarvestedArc per ``dcat:Dataset`` entity in the graph (in
        practice always exactly one: ``DcatApSitemap`` extracts a
        single-dataset subgraph per discovery result).
        """
        _ = graph  # Access via ``stable`` (call-scoped wrap).
        _ = context  # Discovery context unused; the dataset IRI is the identity.
        subjects = stable.subjects_of_type(DCAT.Dataset)
        if not subjects:
            raise ValueError("Graph does not contain a dcat:Dataset entity")

        run = _CkanextDcatRun(self, stable, self._spatial_extent_max_chars)
        return [run.map_arc(subject.node) for subject in subjects]


@dataclass(frozen=True)
class _CkanextDcatRun:
    """One ``map_graph`` call: owns the StableGraph explicitly (not on the mapper)."""

    mapper: CkanextDcatMapper
    stable: StableGraph
    spatial_extent_max_chars: int

    def view(self, subject: Node) -> ResourceView:
        """ResourceView for ``subject`` on this call's StableGraph."""
        return self.stable.view(subject)

    def map_arc(self, subject: Node) -> HarvestedArc:
        warnings: list[str] = []
        title = self._title(subject)
        identifier = self._investigation_identifier(subject, title)

        investigation = self._map_investigation(subject, identifier=identifier, title=title, warnings=warnings)
        study = self._map_study(subject, identifier, title=title, warnings=warnings)
        investigation.AddStudy(study)
        assay = self._map_assay(subject, identifier, title=title)
        investigation.AddAssay(assay)
        study.RegisterAssay(assay.Identifier)
        # Dataset / distribution ``dcterms:license`` → ``ARC.License`` only (#530 / #672).
        return HarvestedArc.from_arctrl(
            ARC.from_arc_investigation(investigation, license=self._license(subject)),
            warnings=tuple(warnings),
        )

    def _license(self, subject: Node) -> License | None:
        """ARC licence from dataset or distribution ``dcterms:license`` (unique, sorted, joined)."""
        dataset = self.view(subject)
        licenses = self._license_texts(dataset)
        for dist in dataset.resources(DCAT.distribution):
            licenses.extend(self._license_texts(dist))
        unique = sorted(set(licenses))
        if not unique:
            return None
        return self.mapper.license("; ".join(unique))

    @staticmethod
    def _license_texts(view: ResourceView) -> list[str]:
        """``dcterms:license`` texts; a blank ``dct:LicenseDocument`` yields its title, else its identifier."""
        texts = view.texts(DCTERMS.license)
        for document in view.resources(DCTERMS.license):
            if document.iri is None:
                label = document.literal(DCTERMS.title) or document.literal(DCTERMS.identifier)
                if label:
                    texts.append(str(label))
        return texts

    def _map_investigation(
        self,
        subject: Node,
        *,
        identifier: str,
        title: str,
        warnings: list[str],
    ) -> ArcInvestigation:
        description = self.view(subject).text(DCTERMS.description) or ""
        inv = ArcInvestigation.create(
            identifier=identifier,
            title=title,
            description=description,
            public_release_date=self._release_date(subject),
        )
        self._add_creator_contacts(inv, subject)
        require_nonempty_person_given_names(inv)
        self._add_investigation_comments(inv, subject, warnings=warnings)
        self._add_ontology_sources(inv)
        return inv

    def _add_creator_contacts(self, inv: ArcInvestigation, subject: Node) -> None:
        """``dcterms:creator`` → ``author`` contact; no given name → ``Creator Organization`` comment."""
        for creator in self.view(subject).resources(DCTERMS.creator):
            name = creator.text(FOAF.name)
            if not name:
                continue
            parts = split_display_name(name)
            if parts.given is None:
                add_creator_organization(inv, name)
                continue
            mbox = creator.object_node(FOAF.mbox)
            email = str(mbox).removeprefix("mailto:") if mbox is not None else None
            person = Person.create(first_name=parts.given, last_name=parts.family, email=email)
            add_contact(inv, person, "author")

    def _release_date(self, subject: Node) -> str | None:
        """RO-Crate ``datePublished``: ``dcterms:issued``, else ``dcterms:modified``."""
        return iso_date(self.view(subject).text(DCTERMS.issued)) or iso_date(self.view(subject).text(DCTERMS.modified))

    def _map_study(self, subject: Node, investigation_id: str, *, title: str, warnings: list[str]) -> ArcStudy:
        description = self.view(subject).text(DCTERMS.description) or ""
        study = ArcStudy.create(
            identifier=f"{investigation_id}_study",
            title=title,
            description=description,
            public_release_date=self._release_date(subject),
        )
        study.AddTable(self._create_dataset_processing_table(subject))
        if spatial_sampling := self._create_spatial_sampling_table(subject, warnings):
            study.AddTable(spatial_sampling)
        return study

    def _create_spatial_sampling_table(self, subject: Node, warnings: list[str]) -> ArcTable | None:
        """Study Spatial Sampling with a ``Bounding Box`` covering the dataset's WKT geometries (#756)."""
        spatial = self.view(subject).resource(DCTERMS.spatial)
        if spatial is None:
            return None
        try:
            bbox = wkt_bounding_box(self._wkt_literals(spatial))
        except WktError as error:
            message = f"Bounding Box of {subject}: no box, {error}"
            logger.warning(message)
            warnings.append(message)
            return None
        if bbox is None:
            return None
        table = ArcTable.init("Spatial Sampling")
        table.AddColumn(
            CompositeHeader.parameter(OntologyAnnotation(name="Bounding Box")),
            [CompositeCell.term(OntologyAnnotation(name=bbox))],
        )
        return table

    def _wkt_literals(self, spatial: ResourceView) -> set[str]:
        """Distinct ``locn:geometry`` WKT literals of a ``dcterms:spatial`` location."""
        return {
            str(geometry).strip()
            for geometry in self.stable.graph.objects(spatial.node, LOCN.geometry)
            if isinstance(geometry, Literal) and geometry.datatype == GSP.wktLiteral
        }

    def _map_assay(self, subject: Node, investigation_id: str, *, title: str) -> ArcAssay:
        assay = ArcAssay.create(
            identifier=f"{investigation_id}_assay",
            title=title,
            measurement_type=OntologyAnnotation(name="Data Collection"),
            technology_type=OntologyAnnotation(name="Data Repository"),
        )
        assay.TechnologyPlatform = OntologyAnnotation(name="DCAT-AP Catalog")
        table = self._create_distribution_table(subject)
        if table.ColumnCount:
            assay.AddTable(table)
        return assay

    def _create_dataset_processing_table(self, subject: Node) -> ArcTable:
        table = ArcTable.init("Dataset Processing")
        table.AddColumn(
            CompositeHeader.parameter(OntologyAnnotation(name="Processing Description")),
            [CompositeCell.term(OntologyAnnotation(name="Published dataset metadata harvested via DCAT-AP."))],
        )
        languages = self.view(subject).texts(DCTERMS.language)
        if languages:
            table.AddColumn(
                CompositeHeader.parameter(OntologyAnnotation(name="Language")),
                [CompositeCell.term(OntologyAnnotation(name="; ".join(languages)))],
            )
        return table

    def _create_distribution_table(self, subject: Node) -> ArcTable:
        distributions = self.view(subject).resources(DCAT.distribution)
        urls = _present(d.text(DCAT.accessURL) or d.text(DCAT.downloadURL) for d in distributions)

        table = ArcTable.init("Measurement")
        if urls:
            table.AddColumn(
                CompositeHeader.output(IOType.of_string("URI")),
                [CompositeCell.free_text(urls[0])],
            )

        titles = _present(d.text(DCTERMS.title) for d in distributions)
        if titles:
            table.AddColumn(CompositeHeader.comment("Distribution Title"), [CompositeCell.free_text("; ".join(titles))])

        formats = _present(d.text(DCTERMS.format) for d in distributions)
        if formats:
            table.AddColumn(
                CompositeHeader.comment("Format"), [CompositeCell.free_text("; ".join(sorted(set(formats))))]
            )

        if urls:
            table.AddColumn(CompositeHeader.comment("Access URL"), [CompositeCell.free_text("; ".join(urls))])

        # Licence is on ``ARC.License`` only (#530 / #672) — no Assay Comment [License].
        return table

    def _add_investigation_comments(
        self,
        inv: ArcInvestigation,
        subject: Node,
        *,
        warnings: list[str],
    ) -> None:
        view = self.view(subject)

        source_identifier = view.text(DCTERMS.identifier)
        if source_identifier:
            inv.Comments.append(Comment.create("Source Identifier", source_identifier))

        landing_page = next(filter(_http_iri, view.texts(DCAT.landingPage)), None) or _http_iri(view.iri)
        if landing_page:
            inv.Comments.append(Comment.create("Landing Page", landing_page))

        modified = view.text(DCTERMS.modified)
        if date_modified := date_modified_comment(modified):
            inv.Comments.append(date_modified)

        add_keyword_comments(inv, subjects=[(label, None) for label in view.texts(DCAT.keyword)])

        languages = view.texts(DCTERMS.language)
        if languages:
            inv.Comments.append(Comment.create("Language", "; ".join(languages)))

        publisher = view.resource(DCTERMS.publisher)
        publisher_label = self._org_label(publisher, FOAF.name) if publisher else None
        if publisher_label:
            inv.Comments.append(Comment.create("Publisher", publisher_label))

        contact_point = view.resource(DCAT.contactPoint)
        contact_label = self._org_label(contact_point, VCARD.fn) if contact_point else None
        if contact_label:
            inv.Comments.append(Comment.create("Contact Point", contact_label))

        spatial = view.resource(DCTERMS.spatial)
        if spatial is not None:
            inv.Comments.append(Comment.create("Spatial Extent", self._spatial_extent_text(view, spatial, warnings)))

    def _spatial_extent_text(self, view: ResourceView, spatial: ResourceView, warnings: list[str]) -> str:
        """WKT of the dataset location, or the placeholder when it is missing or over the configured cap."""
        wkt = "; ".join(sorted(self._wkt_literals(spatial)))
        if not wkt:
            return _SPATIAL_EXTENT_PLACEHOLDER
        if len(wkt) > self.spatial_extent_max_chars:
            message = (
                f"Spatial Extent of {view.iri}: WKT of {len(wkt)} characters exceeds "
                f"spatial_extent_max_chars={self.spatial_extent_max_chars}; keeping placeholder"
            )
            logger.warning(message)
            warnings.append(message)
            return _SPATIAL_EXTENT_PLACEHOLDER
        return wkt

    @staticmethod
    def _add_ontology_sources(inv: ArcInvestigation) -> None:
        inv.OntologySourceReferences.append(
            OntologySourceReference.create(
                name="DCAT",
                file="http://www.w3.org/ns/dcat#",
                version="",
                description="Data Catalog Vocabulary (DCAT-AP)",
            )
        )

    @classmethod
    def _org_label(cls, org: ResourceView, *name_predicates: URIRef) -> str | None:
        raw = org.text(*name_predicates)
        if not raw:
            return None
        return cls._clean_org_label(raw)

    @staticmethod
    def _clean_org_label(raw: str) -> str:
        """Unwrap ckanext-dcat's raw CKAN JSON-string org fields, else pass through.

        Some ckanext-dcat deployments serialize CKAN's raw ``maintainer``/
        ``author`` JSON string directly as the ``vcard:fn`` / ``foaf:name``
        literal instead of a plain display name -- either a bare object
        (``{"maintainer_name": "...", "maintainer_email": "..."}``) or,
        matching CKAN's own ``author``/``maintainer`` package fields, a
        single-element array of one (``[{"maintainer_name": "...", ...}]``).
        Recover a readable label when possible.
        """
        text = raw.strip()
        if not ((text.startswith("{") and text.endswith("}")) or (text.startswith("[") and text.endswith("]"))):
            return text
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return text
        if isinstance(data, list):
            data = data[0] if len(data) == 1 and isinstance(data[0], dict) else None
        if not isinstance(data, dict):
            return text
        name = next((str(data[key]).strip() for key in _ORG_NAME_KEYS if data.get(key)), None)
        email = next((str(data[key]).strip() for key in _ORG_EMAIL_KEYS if data.get(key)), None)
        if name and email:
            return f"{name} <{email}>"
        return name or text

    def _title(self, subject: Node) -> str:
        title = (self.view(subject).text(DCTERMS.title) or "").strip()
        if title:
            return title
        raise ValueError("dcat:Dataset has no usable dcterms:title; refusing Untitled fallback")

    def _investigation_identifier(self, subject: Node, title: str) -> str:
        slug = self.mapper.sanitize_identifier(str(subject))
        if slug:
            return slug
        title_slug = self.mapper.to_identifier_slug(title)
        if title_slug:
            return title_slug
        raise ValueError("dcat:Dataset has no usable Investigation identifier; refusing untitled fallback")
