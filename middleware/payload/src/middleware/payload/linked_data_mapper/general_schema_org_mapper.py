"""Mapper module for converting Schema.org RDF graphs to ARC objects.

Registered as ``MapperType.schema_org_general``. Field access goes through StableGraph /
ResourceView; ARC assembly and Schema.org→ARC policy stay here. Authoritative field tables:
``docs/mappers/schemaorg.md``.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator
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
    Publication,
)
from arctrl.py.Core.ontology_source_reference import OntologySourceReference  # type: ignore[import-untyped]
from arctrl.py.license import License  # type: ignore[import-untyped]
from rdflib import Graph, Literal, URIRef
from rdflib.term import Node

from middleware.payload.arc_dates import date_modified_comment
from middleware.payload.harvested_arc import HarvestedArc
from middleware.payload.iso_dates import iso_date
from middleware.payload.keyword_comments import add_keyword_comments
from middleware.payload.linked_data_mapper.linked_data_mapper import LinkedDataMapper
from middleware.payload.linked_data_mapper.stable_graph import (
    SCHEMA_ORG_NAMESPACES,
    ResourceView,
    StableGraph,
    http_iri,
)
from middleware.payload.mapper_config import IdentifierSource, MapperConfig, MapperType
from middleware.payload.mapping_context import MappingContext
from middleware.payload.person_contacts import (
    add_contact,
    add_creator_organization,
    orcid_id,
    publication_authors,
    require_nonempty_person_given_names,
)
from middleware.payload.person_names import split_display_name
from middleware.payload.placeholders import PlaceholderConfig

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _IdentifierPlan:
    """Resolved investigation identifier and DOI metadata for one Dataset."""

    investigation_id: str
    publication_doi: str | None
    alternate_dois: tuple[str, ...]


@LinkedDataMapper.register(MapperType.schema_org_general)
class GeneralSchemaOrgMapper(LinkedDataMapper):
    """Maps a Schema.org RDF graph to ARC objects.

    RDF reads use the ``StableGraph`` passed into ``_map_graph`` (via a per-call
    ``_SchemaOrgRun``); identifier cascade and publisher policy stay here.
    """

    def __init__(
        self,
        placeholders: PlaceholderConfig,
        *,
        affiliation_from_street_address: bool = False,
        identifier_source: IdentifierSource = IdentifierSource.source_url,
    ) -> None:
        """Create a mapper.

        ``affiliation_from_street_address`` opts in to the street-address affiliation rule;
        ``identifier_source="dataset_url"`` derives the id from the page's own URL, not the discovery URL.
        """
        super().__init__(placeholders)
        self.affiliation_from_street_address = affiliation_from_street_address
        try:
            self.identifier_source = IdentifierSource(identifier_source)
        except ValueError as exc:
            allowed = ", ".join(member.value for member in IdentifierSource)
            raise ValueError(f"identifier_source must be one of: {allowed}; got {identifier_source!r}") from exc

    @classmethod
    @override
    def from_config(cls, config: MapperConfig, *, resource_base_url: str | None = None) -> GeneralSchemaOrgMapper:
        """Construct a mapper from repository mapper configuration."""
        _ = resource_base_url  # Schema.org subjects are already absolute IRIs; unused here.
        return cls(
            config.placeholders,
            affiliation_from_street_address=config.affiliation_from_street_address,
            identifier_source=config.identifier_source,
        )

    @override
    def _stable_wrap(self, graph: Graph) -> StableGraph:
        """Wrap with Schema.org http/https term aliases and ``schema:name`` labels."""
        return StableGraph.wrap(
            graph,
            term_namespaces=SCHEMA_ORG_NAMESPACES,
            label_predicates=tuple(ns.name for ns in SCHEMA_ORG_NAMESPACES),
        )

    @override
    def _map_graph(self, graph: Graph, context: MappingContext, stable: StableGraph) -> Iterable[HarvestedArc]:
        """Map an RDF graph to harvested ARCs with composition counts.

        Yields one HarvestedArc per schema:Dataset entity in the graph.
        """
        _ = graph  # Access via ``stable`` (call-scoped wrap).
        dataset_views = stable.subjects_of_types(*(schema.Dataset for schema in SCHEMA_ORG_NAMESPACES))
        if not dataset_views:
            raise ValueError("Graph does not contain a Schema.org Dataset entity")

        # Page-level harvest_source_id / source_url is one catalog unit. When a page
        # embeds multiple Datasets, prefer per-subject graph identifiers so ARCs do
        # not collide on Investigation.identifier (see schemaorg-to-arc-mapping).
        use_page_harvest_id = len(dataset_views) == 1
        for dataset in dataset_views:
            yield _SchemaOrgRun(self, stable).map_arc(
                dataset.node,
                context,
                use_page_harvest_id=use_page_harvest_id,
            )


@dataclass(frozen=True)
class _SchemaOrgRun:
    """One ``map_graph`` call: owns the StableGraph explicitly (not on the mapper)."""

    mapper: GeneralSchemaOrgMapper
    stable: StableGraph

    def view(self, subject: Node) -> ResourceView:
        """ResourceView for ``subject`` on this call's StableGraph."""
        return self.stable.view(subject)

    def map_arc(
        self,
        subject: Node,
        context: MappingContext,
        *,
        use_page_harvest_id: bool = True,
    ) -> HarvestedArc:
        warnings: list[str] = []
        title, title_fallback_source = self._resolve_dataset_title(subject, context)
        identifier_plan = self._plan_investigation_identifier(
            subject,
            context,
            use_page_harvest_id=use_page_harvest_id,
        )
        publication_doi = identifier_plan.publication_doi

        investigation = self._map_investigation(
            subject,
            title=title,
            identifier_plan=identifier_plan,
            title_fallback_source=title_fallback_source,
            warnings=warnings,
        )
        study = self._map_study(
            subject,
            title=title,
            release_date=investigation.PublicReleaseDate or None,
            creation_date=investigation.SubmissionDate or None,
        )
        investigation.AddStudy(study)
        assay = self._map_assay(subject, context, title=title, doi=publication_doi)
        investigation.AddAssay(assay)
        study.RegisterAssay(assay.Identifier)
        return HarvestedArc.from_arctrl(
            ARC.from_arc_investigation(investigation, license=self._license(subject)),
            warnings=tuple(warnings),
        )

    def _license(self, subject: Node) -> License | None:
        """ARC licence from ``schema:license``: a CreativeWork's ``url`` wins over its label."""
        for res in self.view(subject).schema_resources("license"):
            url = res.schema_text("url")
            if url:
                return self.mapper.license(url, name=res.schema_text("name"))
        return self.mapper.license(self.view(subject).schema_text("license"))

    def _resolve_dataset_title(self, subject: Node, context: MappingContext) -> tuple[str, str | None]:
        """Resolve a non-empty title, or fail closed (no ``Untitled`` fallback).

        Tries, in order: ``schema:name``, ``schema:headline``, the first
        non-empty ``schema:alternativeHeadline``, then (``html_jsonld`` sources
        only) the HTML ``citation_title``/``<title>`` hint carried on
        ``context.html_title``. Returns ``(title, fallback_source)`` —
        ``fallback_source`` is ``None`` when ``schema:name`` itself was used,
        else a short label identifying which fallback won (logged and recorded
        as a Comment by the caller, since a title fallback should never be
        silent).
        """
        name = (self.view(subject)["name"] or "").strip()
        if name:
            return name, None

        headline = (self.view(subject)["headline"] or "").strip()
        if headline:
            return headline, "headline"

        # Deliberately the casefold-alphabetically first value, not the one that
        # appeared first in the source document. RDF gives no ordering to
        # repeated predicates (no @list is involved), so document order simply
        # does not survive into the graph: reading raw objects returns them in
        # rdflib store order, which is an implementation detail. It differs
        # between running from source and running the shipped PyInstaller
        # binary, which would make the same record map to different titles in
        # development and in production. schema_texts() is deduped and sorted,
        # so it is stable everywhere.
        for alternative in self.view(subject).schema_texts("alternativeHeadline"):
            text = str(alternative).strip()
            if text:
                return text, "alternativeHeadline"

        html_title = (context.html_title() if context.html_title is not None else None) or ""
        html_title = html_title.strip()
        if html_title:
            return html_title, "html_title"

        raise ValueError(
            "Schema.org Dataset has no usable title "
            "(schema:name, headline, alternativeHeadline, or page title); refusing Untitled fallback"
        )

    def _add_title_fallback_comment(
        self,
        inv: ArcInvestigation,
        subject: Node,
        source: str | None,
        title: str,
        warnings: list[str],
    ) -> None:
        """Warn and record a Comment when the title came from a fallback, not schema:name."""
        if source is None:
            return
        subject_id = self.view(subject).iri or title
        message = f"Schema.org Dataset {subject_id} used title fallback {source!r}: resolved title={title!r}"
        logger.warning(message)
        warnings.append(message)
        inv.Comments.append(Comment.create("Title Source", source))

    def _study_assay_identifier(self, title: str) -> str:
        identifier = self.mapper.to_identifier_slug(title)
        if identifier is None:
            raise ValueError(f"Schema.org Dataset title {title!r} does not yield a usable Study/Assay identifier slug")
        return identifier

    def _canonical_http_identifier(self, subject: Node, term: str) -> str | None:
        iris = [iri for obj in self.view(subject).schema_objects(term) if (iri := http_iri(obj))]
        if not iris:
            return None
        return min(iris, key=lambda iri: (iri.casefold(), iri))

    def _resolve_graph_url_identifier(self, subject: Node) -> str | None:
        for term in ("url", "sameAs"):
            identifier = self._canonical_http_identifier(subject, term)
            if identifier:
                return self.mapper.sanitize_identifier(identifier)
        subject_iri = http_iri(subject)
        return self.mapper.sanitize_identifier(subject_iri) if subject_iri else None

    def _plan_investigation_identifier(
        self,
        subject: Node,
        context: MappingContext,
        *,
        use_page_harvest_id: bool = True,
    ) -> _IdentifierPlan:
        all_dois = self.view(subject).schema_dois("identifier")
        publication_doi = self.mapper.pick_canonical_doi(all_dois)
        alternate_dois = tuple(doi for doi in all_dois if doi != publication_doi) if publication_doi else ()

        if use_page_harvest_id and self.mapper.identifier_source != IdentifierSource.dataset_url:
            harvest_id = self.mapper.resolve_harvest_source_identifier(context)
            if harvest_id:
                return _IdentifierPlan(harvest_id, publication_doi, alternate_dois)

        graph_id = self._resolve_graph_url_identifier(subject)
        if graph_id:
            return _IdentifierPlan(graph_id, publication_doi, alternate_dois)

        if publication_doi:
            return _IdentifierPlan(publication_doi, publication_doi, alternate_dois)

        raise ValueError(
            "Schema.org Dataset has no stable identifier "
            "(DOI, http(s) URL, or source URL); refusing blank-node identifier"
        )

    def _map_investigation(
        self,
        subject: Node,
        *,
        title: str,
        identifier_plan: _IdentifierPlan,
        title_fallback_source: str | None = None,
        warnings: list[str],
    ) -> ArcInvestigation:
        plan = identifier_plan
        identifier = plan.investigation_id

        description = self.view(subject)["description"] or ""
        # Release date (RO-Crate datePublished): datePublished, else dateModified, else dateCreated.
        # Left as None, ARCtrl stamps the serialisation time instead (#407); "" would be written as an empty date.
        dates = {
            term: self._source_date(subject, term, warnings)
            for term in ("datePublished", "dateModified", "dateCreated")
        }
        release_date = next((iso for iso, _ in dates.values() if iso), None)

        inv = ArcInvestigation.create(
            identifier=identifier,
            title=title,
            description=description,
            submission_date=dates["dateCreated"][0],
            public_release_date=release_date,
        )
        for term, (iso, raw) in dates.items():
            if raw and not iso:
                inv.Comments.append(Comment.create(f"Unparsed {term}", raw))
        modified = date_modified_comment(dates["dateModified"][0])
        if modified:
            inv.Comments.append(modified)

        self._add_contacts(inv, subject)
        self._add_publications(inv, subject, title=title, doi=plan.publication_doi)
        self._add_alternate_identifier_comments(inv, plan.alternate_dois)
        self._add_title_fallback_comment(inv, subject, title_fallback_source, title, warnings)
        self._add_investigation_comments(inv, subject)
        self._add_ontology_sources(inv)
        return inv

    def _source_date(
        self,
        subject: Node,
        term: str,
        warnings: list[str],
    ) -> tuple[str | None, str | None]:
        """``(iso, raw)`` for a Schema.org date term; non-ISO values are logged, never passed on raw."""
        raw = (self.view(subject)[term] or "").strip() or None
        iso = iso_date(raw)
        if raw and iso != raw:
            subject_id = self.view(subject).iri or "(blank node)"
            if iso:
                message = f"Schema.org {term} {raw!r} of {subject_id} is not ISO 8601; normalised to {iso}"
            else:
                message = f"Schema.org {term} {raw!r} of {subject_id} is not a date; kept as Comment only"
            logger.warning(message)
            warnings.append(message)
        return iso, raw

    @staticmethod
    def _add_alternate_identifier_comments(inv: ArcInvestigation, alternate_dois: tuple[str, ...]) -> None:
        for doi in alternate_dois:
            inv.Comments.append(Comment.create("Alternate Identifier", doi))

    @staticmethod
    def _add_ontology_sources(inv: ArcInvestigation) -> None:
        inv.OntologySourceReferences.append(
            OntologySourceReference.create(
                name="SCHEMAORG",
                file="https://schema.org/",
                version="",
                description="Schema.org vocabulary for structured data",
            )
        )
        for name, url, desc in [
            ("NCIT", "http://purl.obolibrary.org/obo/ncit.owl", "NCI Thesaurus"),
            ("EDAM", "http://edamontology.org", "EDAM Bioinformatics Ontology"),
        ]:
            inv.OntologySourceReferences.append(
                OntologySourceReference.create(name=name, file=url, version="", description=desc)
            )

    def _add_contacts(self, inv: ArcInvestigation, subject: Node) -> None:
        """Contacts from ``creator`` and ``author`` (role author), then ``contributor``.

        One contact per person (same ORCID, else same given and family name): a person listed
        again adds its role to the existing contact. e!DAL's ``author`` repeats the creators and
        the contributors.
        """
        for term, role in (("creator", "author"), ("author", "author"), ("contributor", "contributor")):
            for node in sorted(self.view(subject).schema_objects(term), key=self._contact_sort_key):
                self._append_contact(inv, node, role)
        require_nonempty_person_given_names(inv)

    def _contact_sort_key(self, node: Node) -> tuple[str, str, str, tuple[int, str]]:
        """Stable sort key: family, given, display name, then node identity without BNode labels."""
        given, family = self._person_names(node)
        display = str(node).strip() if isinstance(node, Literal) else self.view(node)["name"] or ""
        return (
            (family or "").casefold(),
            (given or "").casefold(),
            display.casefold(),
            self.stable.sort_key(node),
        )

    def _append_contact(self, inv: ArcInvestigation, node: Node, role: str) -> None:
        if not isinstance(node, Literal) and self.view(node).schema_is_type("Organization"):
            self._append_organization_comment(inv, node, role)
            return
        person = self._node_to_person(node)
        if person is None:
            return
        add_contact(inv, person, role, match_name=True)

    def _append_organization_comment(self, inv: ArcInvestigation, node: Node, role: str) -> bool:
        """Append Organization comment(s). Return True if a comment was emitted."""
        org_name = self.view(node)["name"]
        if not org_name:
            if isinstance(node, URIRef):
                org_name = str(node)
            else:
                return False
        org_url = self.view(node)["url"] or (str(node) if isinstance(node, URIRef) else None)
        if role == "author":
            add_creator_organization(inv, org_name, org_url)
            return True
        comment_name = "Publisher" if role == "publisher" else role.capitalize()
        inv.Comments.append(Comment.create(comment_name, org_name))
        if org_url and org_url != org_name:
            inv.Comments.append(Comment.create(f"{comment_name} URL", org_url))
        return True

    def _person_orcid(self, node: Node) -> str | None:
        """Bare ORCID iD of a Person, from its ``@id`` or its ``identifier``.

        ``identifier`` may be an ORCID string or URL, or a ``PropertyValue`` whose ``value``
        is an orcid.org URL or, with a ``propertyID`` naming ORCID, a bare iD.
        """
        if isinstance(node, Literal):
            return None
        view = self.view(node)
        if orcid := orcid_id(view.iri):
            return orcid
        candidates: set[str] = set()
        for obj in view.schema_objects("identifier"):
            if isinstance(obj, Literal):
                values = [str(obj)]
            else:
                ident = self.view(obj)
                named_orcid = any("orcid" in pid.casefold() for pid in ident.schema_texts("propertyID"))
                values = [ident.iri or ""] + [
                    value
                    for value in ident.schema_texts("value") + ident.schema_texts("url")
                    # A bare iD needs a propertyID naming ORCID; orcid_id checks a URL's host itself.
                    if named_orcid or value.strip().casefold().startswith(("http://", "https://"))
                ]
            candidates.update(orcid for value in values if (orcid := orcid_id(value)))
        return min(candidates) if candidates else None

    def _person_names(self, node: Node) -> tuple[str | None, str]:
        """Return ``(given, family)`` or ``(None, ...)`` when given name would be empty."""
        if isinstance(node, Literal):
            parts = split_display_name(str(node))
            return parts.given, parts.family

        if self.view(node).schema_is_type("Organization"):
            return None, self.view(node)["name"] or ""

        given = (self.view(node)["givenName"] or "").strip()
        family = (self.view(node)["familyName"] or "").strip()
        name = self.view(node)["name"]

        if not given and name:
            parts = split_display_name(name)
            if parts.given:
                given = parts.given
            if not family:
                family = parts.family

        if not given:
            return None, family
        return given, family

    def _node_to_person(self, node: Node) -> Person | None:
        if isinstance(node, Literal):
            parts = split_display_name(str(node))
            if parts.given is None:
                if parts.family:
                    raise ValueError(f"Person contact must have a non-empty given name (last_name={parts.family!r})")
                return None
            return Person.create(last_name=parts.family, first_name=parts.given)

        if self.view(node).schema_is_type("Organization"):
            return None

        given, family = self._person_names(node)
        email = self.view(node)["email"]
        url = self.view(node)["url"]

        if given is None:
            if family or self.view(node)["name"]:
                raise ValueError(f"Person contact must have a non-empty given name (last_name={family!r})")
            return None

        address = self._extract_address(node)
        affiliation = self._extract_affiliation(node) or self._affiliation_from_flat_address(node)
        arc_person = Person.create(
            orcid=self._person_orcid(node),
            last_name=family,
            first_name=given,
            email=email,
            address=address,
            affiliation=affiliation or "",
        )
        if url:
            arc_person.Comments.append(Comment.create("URL", url))
        return arc_person

    def _extract_affiliation(self, node: Node) -> str | None:
        aff_node = self.view(node).schema_object_node("affiliation")
        if aff_node is None:
            return None
        if isinstance(aff_node, Literal):
            return str(aff_node).strip() or None
        return self.view(aff_node)["name"]

    def _affiliation_from_flat_address(self, node: Node) -> str | None:
        """First comma-separated segment of a plain-string ``address`` (or ``streetAddress`` when opted in).

        e!DAL gives no ``affiliation`` and writes the institute at the start of a flat
        address ("Leibniz Institute … (IPK), Seeland OT Gatersleben, Corrensstraße 3, …").
        A structured PostalAddress has no organisation, so it yields nothing unless
        ``affiliation_from_street_address`` is on (e!DAL starts ``streetAddress`` with the institute).
        """
        addr_node = self.view(node).schema_object_node("address")
        if addr_node is None:
            return None
        if isinstance(addr_node, Literal):
            text = str(addr_node)
        elif self.mapper.affiliation_from_street_address:
            text = self.view(addr_node)["streetAddress"] or ""
        else:
            return None
        return next((part.strip() for part in text.split(",") if part.strip()), None)

    def _extract_address(self, node: Node) -> str | None:
        addr_node = self.view(node).schema_object_node("address")
        if addr_node is None:
            return None
        if isinstance(addr_node, Literal):
            text = str(addr_node)
            # e!DAL renders empty addresses as " ,  , ".
            return text if text.replace(",", "").strip() else None
        parts = [
            self.view(addr_node)["streetAddress"],
            self.view(addr_node)["postalCode"],
            self.view(addr_node)["addressLocality"],
            self.view(addr_node)["addressRegion"],
            self.view(addr_node)["addressCountry"],
        ]
        return ", ".join(p for p in parts if p) or None

    def _add_publications(self, inv: ArcInvestigation, subject: Node, *, title: str, doi: str | None) -> None:
        if doi:
            inv.Publications.append(
                Publication.create(
                    title=title,
                    authors=publication_authors(inv),
                    doi=doi,
                )
            )

        for citation in self.view(subject).schema_texts("citation"):
            if citation and citation not in [p.DOI for p in inv.Publications]:
                inv.Publications.append(Publication.create(title=citation[:200], authors=None))

    def _add_investigation_comments(self, inv: ArcInvestigation, subject: Node) -> None:
        add_keyword_comments(inv, subjects=[(label, None) for label in self.view(subject).schema_texts("keywords")])

        # ``schema:license`` feeds ``ARC.License`` only (#571 / #672) — no Investigation Comment.
        for label, term in [
            ("Language", "inLanguage"),
            ("Version", "version"),
            ("URL", "url"),
            ("Landing Page", "url"),
        ]:
            value = self.view(subject).schema_text(term)
            if value and not self.mapper.placeholders.matches(value):
                inv.Comments.append(Comment.create(label, value))

        self._add_publisher_comment(inv, subject)

        conforms_to = self.view(subject).schema_object_node("conformsTo")
        conforms_text = self.stable.object_text(conforms_to)
        if conforms_text:
            inv.Comments.append(Comment.create("Conforms To", conforms_text))

        for dist in self.view(subject).schema_resources("distribution"):
            content_url = dist["contentUrl"] or ""
            if not content_url:
                continue
            encoding = dist["encodingFormat"] or ""
            label = f"{encoding}: {content_url}" if encoding else content_url
            inv.Comments.append(Comment.create("Distribution", label))

    def _iter_preferred_publishers(self, subject: Node) -> Iterator[Node]:
        """Yield publisher resources first (stable order), then optional literal."""
        objects = list(self.view(subject).schema_objects("publisher"))
        non_literals = sorted(
            (obj for obj in objects if not isinstance(obj, Literal)),
            key=self.stable.sort_key,
        )
        yield from non_literals
        lit = self.view(subject).schema_literal("publisher")
        if lit is not None:
            yield Literal(lit.value)

    def _add_publisher_comment(self, inv: ArcInvestigation, subject: Node) -> None:
        for publisher_node in self._iter_preferred_publishers(subject):
            if isinstance(publisher_node, Literal):
                inv.Comments.append(Comment.create("Publisher", str(publisher_node)))
                return
            if self.view(publisher_node).schema_is_type("Organization"):
                if self._append_organization_comment(inv, publisher_node, "publisher"):
                    return
                continue
            pub_name = self.view(publisher_node)["name"]
            if pub_name:
                inv.Comments.append(Comment.create("Publisher", pub_name))
                return
            if isinstance(publisher_node, URIRef):
                inv.Comments.append(Comment.create("Publisher", str(publisher_node)))
                return

    def _resolve_publisher_label(self, subject: Node) -> str | None:
        """Stable publisher display label for protocol/assay notes."""
        for node in self._iter_preferred_publishers(subject):
            if isinstance(node, Literal):
                return str(node)
            name = self.view(node)["name"]
            if name:
                return name
            if isinstance(node, URIRef):
                return str(node)
        return None

    def _map_study(self, subject: Node, *, title: str, release_date: str | None, creation_date: str | None) -> ArcStudy:
        identifier = self._study_assay_identifier(title)
        description = self.view(subject)["description"] or "Imported from Schema.org metadata"

        study = ArcStudy.create(
            identifier=identifier,
            title=title,
            description=description,
            submission_date=creation_date,
            public_release_date=release_date,
        )

        study.AddTable(self._create_data_processing_table(subject))
        return study

    def _create_data_processing_table(self, subject: Node) -> ArcTable:
        table = ArcTable.init("Data Processing")
        note = "Data processing and publication according to Schema.org metadata standard"
        publisher_name = self._resolve_publisher_label(subject)
        if publisher_name:
            note += f" | Publisher: {publisher_name}"

        table.AddColumn(
            CompositeHeader.parameter(OntologyAnnotation(name="Processing Description")),
            [CompositeCell.term(OntologyAnnotation(name=note))],
        )
        return table

    def _map_assay(self, subject: Node, context: MappingContext, *, title: str, doi: str | None = None) -> ArcAssay:
        identifier = self._study_assay_identifier(title)

        assay = ArcAssay.create(
            identifier=identifier,
            title=title,
            measurement_type=OntologyAnnotation(name="Data Collection"),
            technology_type=OntologyAnnotation(name="Data Repository"),
        )
        assay.TechnologyPlatform = OntologyAnnotation(name="Schema.org Data Repository")
        table = self._create_assay_table(subject, context, doi=doi)
        if table.ColumnCount:
            assay.AddTable(table)
        return assay

    def _resolve_assay_url(self, subject: Node, context: MappingContext, doi: str | None) -> str | None:
        """Resolve the landing-page URL for the Measurement output URI cell, or ``None`` when unknown."""
        for term in ("url", "sameAs"):
            iri = self._canonical_http_identifier(subject, term)
            if iri:
                return iri

        subject_iri = http_iri(subject)
        if subject_iri:
            return subject_iri

        if doi:
            return f"https://doi.org/{doi}"

        if context.source_url is not None:
            return context.source_url

        return None

    def _create_assay_table(
        self,
        subject: Node,
        context: MappingContext,
        *,
        doi: str | None = None,
    ) -> ArcTable:
        url = self._resolve_assay_url(subject, context, doi)

        table = ArcTable.init("Measurement")
        if url:
            table.AddColumn(
                CompositeHeader.output(IOType.of_string("URI")),
                [CompositeCell.free_text(url)],
            )

        # Licence is on ``ARC.License`` only (#571 / #672) — no Assay Comment [License].

        publisher_name = self._resolve_publisher_label(subject)
        if publisher_name:
            table.AddColumn(
                CompositeHeader.comment("Publisher"),
                [CompositeCell.free_text(publisher_name)],
            )

        language = self.view(subject)["inLanguage"]
        if language:
            table.AddColumn(
                CompositeHeader.comment("Language"),
                [CompositeCell.free_text(language)],
            )

        dist_entries: list[str] = []
        for dist in self.view(subject).schema_resources("distribution"):
            content_url = dist["contentUrl"] or ""
            if not content_url:
                continue
            encoding = dist["encodingFormat"] or ""
            dist_entries.append(f"{encoding}: {content_url}" if encoding else content_url)
        if dist_entries:
            # One cell per assay row (joined), matching other Measurement columns.
            table.AddColumn(
                CompositeHeader.comment("Distribution"),
                [CompositeCell.free_text("; ".join(dist_entries))],
            )

        return table
