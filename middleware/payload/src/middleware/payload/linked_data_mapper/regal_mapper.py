"""Mapper from Regal ResearchData RDF graphs to ARC RO-Crate JSON-LD.

Field access goes through StableGraph / ResourceView; ARC assembly stays here.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import override
from urllib.parse import quote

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
    Publication,
)
from arctrl.py.Core.ontology_source_reference import OntologySourceReference  # type: ignore[import-untyped]
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS
from rdflib.term import Node

from middleware.payload.arc_dates import date_modified_comment
from middleware.payload.dois import normalize_doi
from middleware.payload.harvested_arc import HarvestedArc
from middleware.payload.keyword_comments import KeywordClassification, add_keyword_comments
from middleware.payload.linked_data_mapper.linked_data_mapper import LinkedDataMapper
from middleware.payload.linked_data_mapper.stable_graph import LabelledNode, ResourceView, StableGraph
from middleware.payload.mapper_config import MapperConfig, MapperType
from middleware.payload.mapping_context import MappingContext
from middleware.payload.person_contacts import (
    add_contact,
    add_creator_organization,
    orcid_id,
    publication_authors,
    require_nonempty_person_given_names,
)
from middleware.payload.placeholders import PlaceholderConfig

logger = logging.getLogger(__name__)

REGAL = Namespace("http://hbz-nrw.de/regal#")
DBO = Namespace("http://dbpedia.org/ontology/")
LV = Namespace("http://purl.org/lobid/lv#")
ORE = Namespace("http://www.openarchives.org/ore/terms/")
JOINED_FUNDING = URIRef("info:regal/regal/joinedFunding")
RESEARCH_DATA_TYPE = REGAL.ResearchData
_AGROVOC_URI = re.compile(r"^https?://aims\.fao\.org/aos/agrovoc/", re.IGNORECASE)
_LOC_LANGUAGE_IRI = re.compile(r"^https?://id\.loc\.gov/vocabulary/iso639-[12]/([a-z]{2,3})$", re.IGNORECASE)

# Predicates handled explicitly; remaining subject predicates become opaque comments.
_KNOWN_PREDICATES = {
    RDF.type,
    DCTERMS.title,
    DCTERMS.alternative,
    DCTERMS.description,
    DCTERMS.creator,
    DCTERMS.contributor,
    DCTERMS.subject,
    DCTERMS.language,
    DCTERMS.hasPart,
    DCTERMS.issued,
    DBO.institution,
    REGAL.doi,
    REGAL.yearOfCopyright,
    REGAL.ddc,
    REGAL.dataOrigin,
    REGAL.fundingId,
    REGAL.fundingProgram,
    REGAL.license,
    REGAL.contentType,
    REGAL.usageManual,
    REGAL.recordingCoordinates,
    REGAL.recordingLocation,
    REGAL.recordingPeriod,
    JOINED_FUNDING,
    SKOS.prefLabel,
    URIRef("http://hbz-nrw.de/regal#projectId"),
    URIRef("http://hbz-nrw.de/regal#accessScheme"),
    URIRef("http://hbz-nrw.de/regal#publishScheme"),
    URIRef("http://hbz-nrw.de/regal#embargoTime"),
    REGAL.catalogId,
    REGAL.itemID,
    REGAL.associatedPublication,
    # Structural contact-order metadata (docs/mappers/regal.md); not an opaque Comment.
    # Publisso sends lv:contributorOrder; it repeats the creator/contributor @list order,
    # which _add_contacts already keeps, so it is not used for sorting.
    LV.contributorOrder,
    REGAL.contributorOrder,
}


@LinkedDataMapper.register(MapperType.regal_general)
class RegalMapper(LinkedDataMapper):
    """Maps a Regal ResearchData RDF graph to ARC objects.

    RDF reads use the ``StableGraph`` passed into ``_map_graph`` (via a per-call
    ``_RegalRun``); Regal ARC policy stays here.
    """

    def __init__(self, resource_base_url: str, placeholders: PlaceholderConfig) -> None:
        """Create a mapper that expands/strips Regal ids with ``resource_base_url``."""
        super().__init__(placeholders)
        self._resource_base_url = resource_base_url.rstrip("/") + "/"

    @classmethod
    @override
    def from_config(cls, config: MapperConfig, *, resource_base_url: str | None = None) -> RegalMapper:
        """Construct a mapper using mapper config or a caller-supplied base URL."""
        base = config.normalize_resource_base_url() or (
            resource_base_url.rstrip("/") + "/" if resource_base_url and resource_base_url.strip() else None
        )
        if base is None:
            raise ValueError("Regal mapper requires resource_base_url on mapper config or a derived fallback")
        return cls(base, config.placeholders)

    @override
    def _stable_wrap(self, graph: Graph) -> StableGraph:
        """Wrap with ``skos:prefLabel`` as the Regal labelled-node policy."""
        return StableGraph.wrap(graph, label_predicates=(SKOS.prefLabel,))

    @override
    def _map_graph(self, graph: Graph, context: MappingContext, stable: StableGraph) -> list[HarvestedArc]:
        """Map an RDF graph to a harvested ARC with composition counts."""
        _ = graph  # Access via ``stable`` (call-scoped wrap).
        _ = context  # Discovery context unused for Regal Investigation.identifier.
        subject = self._find_research_data_subject(stable)
        if subject is None:
            raise ValueError("Graph does not contain a Regal ResearchData entity")

        return [_RegalRun(self, stable, self._resource_base_url).map_arc(subject)]

    @staticmethod
    def _find_research_data_subject(stable: StableGraph) -> Node | None:
        """Pick the ResearchData subject (stable order when several exist)."""
        typed = stable.subjects_of_type(RESEARCH_DATA_TYPE)
        if typed:
            return typed[0].node
        by_content = stable.subjects(REGAL.contentType, Literal("researchData"))
        return by_content[0].node if by_content else None


@dataclass(frozen=True)
class _RegalRun:
    """One ``map_graph`` call: owns the StableGraph explicitly (not on the mapper)."""

    mapper: RegalMapper
    stable: StableGraph
    resource_base_url: str

    def view(self, subject: Node) -> ResourceView:
        """ResourceView for ``subject`` on this call's StableGraph."""
        return self.stable.view(subject)

    def map_arc(self, subject: Node) -> HarvestedArc:
        warnings: list[str] = []
        regal_id, raw_id = self._classify_id(subject)
        doi = self._doi(subject)
        if not regal_id and not doi and not raw_id:
            raise ValueError("Regal record is missing both @id and doi")
        if raw_id:
            warnings.append(
                f"Regal record @id {raw_id} is outside resource_base_url {self.resource_base_url} "
                "and not a frl:/edoweb: id; using it raw"
            )

        investigation = self._map_investigation(subject, regal_id=regal_id, doi=doi, raw_id=raw_id, warnings=warnings)
        study = self._map_study(subject, investigation.Identifier)
        investigation.AddStudy(study)
        assay = self._map_assay(subject, investigation.Identifier, regal_id=regal_id, doi=doi, raw_id=raw_id)
        investigation.AddAssay(assay)
        study.RegisterAssay(assay.Identifier)
        return HarvestedArc.from_arctrl(
            ARC.from_arc_investigation(
                investigation,
                license=self.mapper.license(self._license_value(subject)),
            ),
            warnings=tuple(warnings),
        )

    def _map_investigation(
        self,
        subject: Node,
        *,
        regal_id: str | None,
        doi: str | None,
        raw_id: str | None,
        warnings: list[str],
    ) -> ArcInvestigation:
        title = self._title(subject)
        identifier = self._investigation_identifier(regal_id=regal_id, doi=doi, raw_id=raw_id, title=title)
        description = self._join_texts(subject, DCTERMS.description)
        # dcterms:issued is the publication date (RO-Crate datePublished); Regal has no creation date.
        release_date = self.view(subject).text(DCTERMS.issued) or None

        inv = ArcInvestigation.create(
            identifier=identifier,
            title=title,
            description=description,
            public_release_date=release_date,
        )
        institutions = self._labelled_pairs(subject, DBO.institution)
        affiliation = institutions[0][0] if len(institutions) == 1 else None
        self._add_contacts(inv, subject, affiliation=affiliation, warnings=warnings)
        require_nonempty_person_given_names(inv)
        self._add_publications(inv, subject, title=title, doi=doi)
        self._add_investigation_comments(inv, subject, institutions=institutions)
        landing_page = self._landing_page(regal_id=regal_id, raw_id=raw_id)
        if landing_page:
            inv.Comments.append(Comment.create("Landing Page", landing_page))
        self._add_ontology_sources(inv)
        return inv

    def _map_study(self, subject: Node, investigation_id: str) -> ArcStudy:
        title = self._title(subject)
        description = self._join_texts(subject, DCTERMS.description)
        usage_manual = self.view(subject).text(REGAL.usageManual)
        if usage_manual:
            description = f"{description}\n\nUsage Manual: {usage_manual}".strip()

        study = ArcStudy.create(
            identifier=f"{investigation_id}_study",
            title=title,
            description=description,
            public_release_date=self.view(subject).text(DCTERMS.issued) or None,
        )

        spatial = self._create_spatial_sampling_table(subject)
        if spatial is not None:
            study.AddTable(spatial)

        collection = self._create_data_collection_table(subject)
        if collection is not None:
            study.AddTable(collection)

        study.AddTable(self._create_data_processing_table(subject))
        return study

    def _map_assay(
        self,
        subject: Node,
        investigation_id: str,
        *,
        regal_id: str | None,
        doi: str | None,
        raw_id: str | None,
    ) -> ArcAssay:
        title = self._title(subject)
        assay = ArcAssay.create(
            identifier=f"{investigation_id}_assay",
            title=title,
            measurement_type=OntologyAnnotation(name="Data Collection"),
            technology_type=OntologyAnnotation(name="Data Repository"),
        )
        assay.TechnologyPlatform = OntologyAnnotation(name="Regal Research Data Repository")
        assay.AddTable(self._create_assay_table(subject, regal_id=regal_id, doi=doi, raw_id=raw_id))
        return assay

    def _create_spatial_sampling_table(self, subject: Node) -> ArcTable | None:
        locations = self._labelled_pairs(subject, REGAL.recordingLocation)
        coordinates = self.view(subject).texts(REGAL.recordingCoordinates)
        if not locations and not coordinates:
            return None

        table = ArcTable.init("Spatial Sampling")
        if locations:
            labels = ", ".join(label for label, _ in locations)
            table.AddColumn(
                CompositeHeader.parameter(OntologyAnnotation(name="Location")),
                [CompositeCell.term(OntologyAnnotation(name=labels))],
            )
        if coordinates:
            table.AddColumn(
                CompositeHeader.parameter(OntologyAnnotation(name="Coordinates")),
                [CompositeCell.term(OntologyAnnotation(name="; ".join(coordinates)))],
            )
        return table

    def _create_data_collection_table(self, subject: Node) -> ArcTable | None:
        data_origins = self._labelled_pairs(subject, REGAL.dataOrigin)
        temporal = self.view(subject).text(REGAL.recordingPeriod)
        if not data_origins and not temporal:
            return None

        table = ArcTable.init("Data Collection")
        if data_origins:
            labels = ", ".join(label for label, _ in data_origins)
            table.AddColumn(
                CompositeHeader.parameter(OntologyAnnotation(name="Data Origin")),
                [CompositeCell.term(OntologyAnnotation(name=labels))],
            )
        if temporal:
            table.AddColumn(
                CompositeHeader.parameter(OntologyAnnotation(name="Temporal Extent")),
                [CompositeCell.term(OntologyAnnotation(name=temporal))],
            )
        return table

    def _create_data_processing_table(self, subject: Node) -> ArcTable:
        table = ArcTable.init("Data Processing")
        table.AddColumn(
            CompositeHeader.parameter(OntologyAnnotation(name="Processing Description")),
            [CompositeCell.term(OntologyAnnotation(name="Published research data metadata from a Regal repository"))],
        )

        funders, programs, project_ids = self._funding_values(subject)
        if funders:
            table.AddColumn(
                CompositeHeader.parameter(OntologyAnnotation(name="Funder")),
                [CompositeCell.term(OntologyAnnotation(name="; ".join(funders)))],
            )
        if programs:
            table.AddColumn(
                CompositeHeader.parameter(OntologyAnnotation(name="Funding Program")),
                [CompositeCell.term(OntologyAnnotation(name="; ".join(programs)))],
            )
        if project_ids:
            table.AddColumn(
                CompositeHeader.parameter(OntologyAnnotation(name="Project ID")),
                [CompositeCell.term(OntologyAnnotation(name="; ".join(project_ids)))],
            )

        # Licence is on ``ARC.License`` only (#673 / #672) — no Data Processing Parameter License.

        return table

    def _create_assay_table(
        self,
        subject: Node,
        *,
        regal_id: str | None,
        doi: str | None,
        raw_id: str | None,
    ) -> ArcTable:
        output_uri = self._output_uri(regal_id=regal_id, doi=doi, raw_id=raw_id)
        table = ArcTable.init("Measurement")
        table.AddColumn(
            CompositeHeader.output(IOType.of_string("URI")),
            [CompositeCell.free_text(output_uri)],
        )

        # Licence is on ``ARC.License`` only (#673 / #672) — no Assay Comment [License].

        languages = self._language_value(subject)
        if languages:
            table.AddColumn(CompositeHeader.comment("Language"), [CompositeCell.free_text(languages)])

        parts = self._labelled_pairs(subject, DCTERMS.hasPart)
        if parts:
            urls = [self._resource_url(node_id) for _, node_id in parts if node_id]
            names = [label for label, _ in parts if label]
            if urls:
                table.AddColumn(
                    CompositeHeader.comment("Online Resource"),
                    [CompositeCell.free_text("; ".join(urls))],
                )
            if names:
                table.AddColumn(
                    CompositeHeader.comment("Online Resource Name"),
                    [CompositeCell.free_text("; ".join(names))],
                )

        institutions = self._labelled_pairs(subject, DBO.institution)
        if institutions:
            table.AddColumn(
                CompositeHeader.comment("Institution"),
                [CompositeCell.free_text("; ".join(label for label, _ in institutions))],
            )
        return table

    def _add_contacts(
        self,
        inv: ArcInvestigation,
        subject: Node,
        *,
        affiliation: str | None,
        warnings: list[str],
    ) -> None:
        view = self.view(subject)
        for role, predicate in (("author", DCTERMS.creator), ("contributor", DCTERMS.contributor)):
            # Direct literals, then rdf:List members (JSON-LD @list, source order), then direct
            # resources; direct values in StableGraph order — never rdflib iteration order.
            for lit in view.literals(predicate):
                self._append_contact_from_label(inv, lit.value, role, affiliation=affiliation, node_id=None)
            for member in view.list_members(predicate):
                if isinstance(member, Literal):
                    label = str(member).strip()
                    if label:
                        self._append_contact_from_label(inv, label, role, affiliation=affiliation, node_id=None)
                    continue
                self._append_contact_from_resource(
                    inv, self.view(member), role, affiliation=affiliation, warnings=warnings
                )
            for res in view.resources(predicate):
                if not res.is_list:
                    self._append_contact_from_resource(inv, res, role, affiliation=affiliation, warnings=warnings)

    def _append_contact_from_label(
        self,
        inv: ArcInvestigation,
        label: str,
        role: str,
        *,
        affiliation: str | None,
        node_id: str | None,
    ) -> None:
        person = self._person_from_label(
            inv,
            self._split_regal_agent_label(label),
            affiliation=affiliation,
            role=role,
            node_id=node_id,
        )
        if person is None:
            return
        add_contact(inv, person, role)

    def _append_contact_from_resource(
        self,
        inv: ArcInvestigation,
        res: ResourceView,
        role: str,
        *,
        affiliation: str | None,
        warnings: list[str],
    ) -> None:
        pref_label = res.text(SKOS.prefLabel) or ""
        if not pref_label:
            message = f"Regal {role} entry {res.iri or '(blank node)'} has no skos:prefLabel; skipping contact"
            logger.warning(message)
            warnings.append(message)
            return
        self._append_contact_from_label(
            inv,
            pref_label,
            role,
            affiliation=affiliation,
            node_id=res.iri,
        )

    @staticmethod
    def _split_regal_agent_label(label: str) -> tuple[str, str]:
        """Split Regal agent labels on first ``", "`` → ``(family, given)``.

        PUBLISSO/Regal person ``prefLabel`` values use ``Family, Given`` form.
        Labels without ``", "`` are treated as organization/label agents (empty
        given → Comment path in ``_person_from_label``).
        """
        stripped = label.strip()
        if ", " not in stripped:
            return stripped, ""
        family, given = stripped.split(", ", 1)
        return family.strip(), given.strip()

    @staticmethod
    def _person_from_label(
        inv: ArcInvestigation,
        names: tuple[str, str],
        *,
        affiliation: str | None,
        role: str,
        node_id: str | None,
    ) -> Person | None:
        family, given = names[0].strip(), names[1].strip()
        orcid = orcid_id(node_id)
        if given:
            return Person.create(orcid=orcid, last_name=family, first_name=given, affiliation=affiliation or "")

        # Empty given name: Organization/label agent → Comment; person identity → fail closed.
        if orcid:
            raise ValueError(f"Person contact must have a non-empty given name (last_name={family!r})")
        if not family:
            return None
        if role == "author":
            add_creator_organization(inv, family, node_id)
            return None
        comment_name = role.capitalize()
        value = family if not node_id else f"{family} ({node_id})"
        inv.Comments.append(Comment.create(comment_name, value))
        return None

    def _add_publications(
        self,
        inv: ArcInvestigation,
        subject: Node,
        *,
        title: str,
        doi: str | None,
    ) -> None:
        if doi:
            inv.Publications.append(
                Publication.create(
                    title=title,
                    authors=publication_authors(inv),
                    doi=doi,
                )
            )

        associated = URIRef("http://hbz-nrw.de/regal#associatedPublication")
        for uri in self.view(subject).texts(associated):
            inv.Comments.append(Comment.create("Associated Publication", uri))

    def _add_investigation_comments(
        self,
        inv: ArcInvestigation,
        subject: Node,
        *,
        institutions: list[tuple[str, str | None]],
    ) -> None:
        self._add_simple_comments(inv, subject)
        self._add_keyword_comments(inv, subject)
        self._add_institution_comments(inv, institutions)
        self._add_oai_comments(inv, subject)
        self._add_opaque_comments(inv, subject)

    def _add_simple_comments(self, inv: ArcInvestigation, subject: Node) -> None:
        for label, predicate in [
            ("Alternative Title", DCTERMS.alternative),
            ("Copyright Year", REGAL.yearOfCopyright),
            ("Access Scheme", REGAL.accessScheme),
            ("Publish Scheme", REGAL.publishScheme),
            ("Embargo", REGAL.embargoTime),
            ("Content Type", REGAL.contentType),
            ("Catalog ID", URIRef("http://hbz-nrw.de/regal#catalogId")),
        ]:
            value = self._join_texts(subject, predicate)
            if value:
                inv.Comments.append(Comment.create(label, value))

        # ``regal:license`` feeds ``ARC.License`` only (#673 / #672) — no Investigation Comment.

        languages = self._language_value(subject)
        if languages:
            inv.Comments.append(Comment.create("Language", languages))

        # Regal has no dataset-level modified date; isDescribedBy.modified is when the repository object last changed.
        described_by = self.view(subject).resource(ORE.isDescribedBy)
        modified = date_modified_comment(described_by.text(DCTERMS.modified) if described_by else None)
        if modified:
            inv.Comments.append(modified)

    def _add_keyword_comments(self, inv: ArcInvestigation, subject: Node) -> None:
        # Shared #603 contract: aggregate Keywords + per-term / optional DDC Comments.
        subjects = self._labelled_pairs(subject, DCTERMS.subject)
        add_keyword_comments(
            inv,
            subjects=subjects,
            classifications=[
                KeywordClassification(label, uri) for label, uri in self._labelled_pairs(subject, REGAL.ddc) if uri
            ],
        )
        self._add_subject_comments(inv, subjects)

    @staticmethod
    def _add_subject_comments(inv: ArcInvestigation, subjects: list[tuple[str, str | None]]) -> None:
        """Write AGROVOC subjects as ``subject [<URI>]`` so the API adds its default only when missing (#772)."""
        for label, uri in subjects:
            # ``labelled()`` falls back to the URI as label when the term has no prefLabel.
            if uri and label != uri and _AGROVOC_URI.match(uri):
                inv.Comments.append(Comment.create(f"subject [{uri}]", label))

    @staticmethod
    def _add_institution_comments(
        inv: ArcInvestigation,
        institutions: list[tuple[str, str | None]],
    ) -> None:
        if len(institutions) == 1:
            return
        for label, node_id in institutions:
            value = f"{label} ({node_id})" if node_id else label
            inv.Comments.append(Comment.create("Institution", value))

    def _add_oai_comments(self, inv: ArcInvestigation, subject: Node) -> None:
        for labelled in self._sorted_labelled(self.view(subject).labelled(URIRef("http://hbz-nrw.de/regal#itemID"))):
            inv.Comments.append(Comment.create("OAI Identifier", labelled.label.value))

    def _add_opaque_comments(self, inv: ArcInvestigation, subject: Node) -> None:
        graph = self.stable.graph
        opaque: list[tuple[str, str, str]] = []
        for predicate, obj in graph.predicate_objects(subject):
            if predicate in _KNOWN_PREDICATES:
                continue
            pred_name = str(predicate).rsplit("/", maxsplit=1)[-1].rsplit("#", maxsplit=1)[-1]
            text = self.stable.object_text(obj)
            if not text:
                continue
            opaque.append((str(predicate), pred_name, text))
        opaque.sort(key=lambda item: (item[0].casefold(), item[0], item[2].casefold(), item[2]))
        for _, pred_name, text in opaque:
            inv.Comments.append(Comment.create(pred_name, text))

    @staticmethod
    def _add_ontology_sources(inv: ArcInvestigation) -> None:
        inv.OntologySourceReferences.append(
            OntologySourceReference.create(
                name="REGAL",
                file="http://hbz-nrw.de/regal#",
                version="",
                description="hbz Regal vocabulary",
            )
        )
        inv.OntologySourceReferences.append(
            OntologySourceReference.create(
                name="DDC",
                file="https://www.oclc.org/en/dewey.html",
                version="",
                description="Dewey Decimal Classification",
            )
        )

    def _funding_values(self, subject: Node) -> tuple[list[str], list[str], list[str]]:
        funders: list[str] = []
        programs: list[str] = []
        project_ids: list[str] = []

        joined_nodes = self.view(subject).resources(JOINED_FUNDING)
        if joined_nodes:
            for node_view in joined_nodes:
                program = node_view.text(REGAL.fundingProgramJoined)
                if program:
                    programs.append(program)
                project_id = node_view.text(REGAL.projectIdJoined)
                if project_id:
                    project_ids.append(project_id)
                funding_joined = node_view.resource(REGAL.fundingJoined)
                if funding_joined is not None:
                    label = funding_joined.text(SKOS.prefLabel)
                    if label:
                        funders.append(label)
                    elif funding_joined.iri:
                        funders.append(funding_joined.iri)
            return funders, programs, project_ids

        for label, _ in self._labelled_pairs(subject, REGAL.fundingId):
            funders.append(label)
        programs.extend(self.view(subject).texts(REGAL.fundingProgram))
        project_ids.extend(self.view(subject).texts(REGAL.projectId))
        return funders, programs, project_ids

    def _license_value(self, subject: Node) -> str | None:
        return self.view(subject).text(REGAL.license)

    def _title(self, subject: Node) -> str:
        title = (self.view(subject).text(DCTERMS.title) or "").strip()
        if title:
            return title
        pref = (self.view(subject).text(SKOS.prefLabel) or "").strip()
        if pref:
            return pref
        raise ValueError(
            "Regal ResearchData has no usable title (dcterms:title or skos:prefLabel); refusing Untitled fallback"
        )

    def _doi(self, subject: Node) -> str | None:
        return normalize_doi(self.view(subject).text(REGAL.doi))

    def _classify_id(self, subject: Node) -> tuple[str | None, str | None]:
        """Split the subject IRI into ``(regal_id, raw_id)``; at most one is set.

        A Regal id is a ``resource_base_url`` remainder or a compact ``frl:`` / ``edoweb:`` id. Any other IRI is a raw
        ``@id`` (#749). A blank node, or a subject equal to ``resource_base_url``, carries neither.
        """
        if not isinstance(subject, URIRef):
            return None, None
        value = str(subject)
        if value.startswith(self.resource_base_url):
            return value.removeprefix(self.resource_base_url) or None, None
        if value.startswith(("frl:", "edoweb:")):
            return value, None
        return None, value

    def _landing_page(self, *, regal_id: str | None, raw_id: str | None) -> str | None:
        """Return the Landing Page URL: a Regal id's resource URL, else an ``http(s)`` raw ``@id`` (#749)."""
        if regal_id:
            return self._resource_url(regal_id)
        if raw_id and raw_id.startswith(("http://", "https://")):
            return raw_id
        return None

    def _investigation_identifier(
        self,
        *,
        regal_id: str | None,
        doi: str | None,
        raw_id: str | None,
        title: str,
    ) -> str:
        if regal_id:
            slug = self.mapper.sanitize_identifier(regal_id)
            if slug:
                return slug
        if doi:
            doi_slug = self.mapper.sanitize_identifier(doi)
            if doi_slug:
                return doi_slug
        if raw_id:
            raw_slug = self.mapper.sanitize_identifier(raw_id)
            if raw_slug:
                return raw_slug
        title_slug = self.mapper.to_identifier_slug(title)
        if title_slug:
            return title_slug
        raise ValueError("Regal ResearchData has no usable Investigation identifier; refusing untitled fallback")

    def _output_uri(self, *, regal_id: str | None, doi: str | None, raw_id: str | None) -> str:
        if doi:
            return f"https://doi.org/{doi}"
        if regal_id:
            return self._resource_url(regal_id)
        if raw_id:
            return raw_id
        # Defensive guard: map_arc already refuses when regal_id, doi and raw_id are all missing.
        raise ValueError("Regal ResearchData has no doi or @id for Assay Output URI")

    def _resource_url(self, regal_id: str) -> str:
        """Expand a compact Regal id to an absolute resource URL.

        Absolute ``http(s)`` IRIs (including values already under
        ``resource_base_url`` after JSON-LD expansion) are returned unchanged
        so callers such as ``hasPart`` do not double-prefix.
        """
        if regal_id.startswith(("http://", "https://")):
            return regal_id
        return f"{self.resource_base_url}{quote(regal_id, safe=':')}"

    def _join_texts(self, subject: Node, predicate: Node) -> str:
        return "\n\n".join(self.view(subject).texts(predicate))

    def _language_value(self, subject: Node) -> str:
        """Join ISO 639 codes from ``id.loc.gov`` language IRIs; the label only when there is no such IRI."""
        values: list[str] = []
        for label, node_id in self._labelled_pairs(subject, DCTERMS.language):
            match = _LOC_LANGUAGE_IRI.match(node_id or "")
            value = match.group(1).lower() if match else label
            if value not in values:
                values.append(value)
        return "; ".join(values)

    def _labelled_pairs(self, subject: Node, predicate: Node) -> list[tuple[str, str | None]]:
        labelled = self._sorted_labelled(self.view(subject).labelled(predicate))
        return [(item.label.value, item.stable_id) for item in labelled]

    @staticmethod
    def _sorted_labelled(items: list[LabelledNode]) -> list[LabelledNode]:
        return sorted(
            items,
            key=lambda item: (
                item.label.value.casefold(),
                item.label.value,
                (item.stable_id or "").casefold(),
                item.stable_id or "",
            ),
        )
