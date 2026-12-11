"""Map ``ModsRecord`` to ARC Investigation / Study / Assay (metadata-only)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import ClassVar, override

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
from arctrl.py.license import License  # type: ignore[import-untyped]

from middleware.payload.arc_license import license_from_value
from middleware.payload.data_mapper import DataMapper
from middleware.payload.dois import normalize_doi
from middleware.payload.harvested_arc import HarvestedArc
from middleware.payload.identifiers import sanitize_identifier, to_identifier_slug
from middleware.payload.keyword_comments import add_keyword_comments
from middleware.payload.kinds import PayloadKind
from middleware.payload.mapper_config import MapperConfig, MapperType
from middleware.payload.mapping_context import MappingContext
from middleware.payload.mods.models import ModsName, ModsPlace, ModsRecord
from middleware.payload.parsed_payload import ParsedPayload
from middleware.payload.person_contacts import (
    add_contact,
    orcid_id,
    publication_authors,
    require_nonempty_person_given_names,
)
from middleware.payload.person_names import split_display_name
from middleware.payload.placeholders import PlaceholderConfig

_AUTHOR_ROLE_CODES = frozenset({"aut", "author", "cre", "creator"})
_CONTRIBUTOR_ROLE_CODES = frozenset({"ctb", "contributor"})
_GND_URI_PREFIX = "http://d-nb.info/gnd/"

# MyCoRe MIR licence classification anchors → Creative Commons deed URLs.
_MIR_LICENSE_URLS: dict[str, str] = {
    "cc_by_4.0": "https://creativecommons.org/licenses/by/4.0/",
    "cc_by_sa_4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "cc_by_nc_4.0": "https://creativecommons.org/licenses/by-nc/4.0/",
    "cc_by_nc_sa_4.0": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    "cc_by_nd_4.0": "https://creativecommons.org/licenses/by-nd/4.0/",
    "cc_by_nc_nd_4.0": "https://creativecommons.org/licenses/by-nc-nd/4.0/",
    "cc_zero": "https://creativecommons.org/publicdomain/zero/1.0/",
    "cc0": "https://creativecommons.org/publicdomain/zero/1.0/",
}


@DataMapper.register(MapperType.mods_general)
class ModsMapper(DataMapper[MappingContext]):
    """Map a typed MODS record to a metadata-only ARC (no data-file Outputs)."""

    accepts: ClassVar[PayloadKind] = PayloadKind.mods_record

    def __init__(self, placeholders: PlaceholderConfig | None = None) -> None:
        """Store placeholder config for licence / empty-value handling."""
        self._placeholders = placeholders or PlaceholderConfig()

    @classmethod
    @override
    def from_config(cls, config: MapperConfig, *, resource_base_url: str | None = None) -> ModsMapper:
        """Construct a MODS mapper from repository mapper configuration."""
        _ = resource_base_url
        return cls(config.placeholders)

    @override
    def map(self, payload: ParsedPayload, context: MappingContext) -> Iterable[HarvestedArc]:
        """Map ``mods_record`` payload using discovery context for id fallback."""
        if payload.kind != PayloadKind.mods_record:
            raise ValueError(f"ModsMapper accepts {PayloadKind.mods_record}, got {payload.kind}")
        if not isinstance(payload.value, ModsRecord):
            raise TypeError(f"mods_record value must be ModsRecord, got {type(payload.value)!r}")
        arc = self.map_record(payload.value, context)
        source = self._http_source_url(context.source_url)
        return (HarvestedArc.from_arctrl(arc, source_url=source),)

    def map_record(self, record: ModsRecord, context: MappingContext | None = None) -> ARC:
        """Build an ARC from a MODS intermediate record."""
        ctx = context or MappingContext()
        investigation = self._map_investigation(record, ctx)
        study = self._map_study(record)
        assay = self._map_assay(record, ctx)
        investigation.AddStudy(study)
        investigation.AddAssay(assay)
        study.RegisterAssay(assay.Identifier)
        require_nonempty_person_given_names(investigation)
        license_ = self._license(record)
        return ARC.from_arc_investigation(investigation, license=license_)

    def _map_investigation(self, record: ModsRecord, context: MappingContext) -> ArcInvestigation:
        title = self._require_title(record)
        inv = ArcInvestigation.create(
            identifier=self.resolve_identifier(record, context),
            title=title,
            description=record.abstract,
            submission_date=record.date_issued,
            public_release_date=record.date_issued,
        )
        self._add_contacts(inv, record)
        self._add_publications(inv, record)
        self._add_investigation_comments(inv, record, context)
        return inv

    def _map_study(self, record: ModsRecord) -> ArcStudy:
        title = self._require_title(record)
        study = ArcStudy.create(
            identifier=self._slug_identifier(title, fallback="mods_study"),
            title=title,
            description=record.abstract,
        )
        spatial = self._create_spatial_sampling_table(record)
        if spatial is not None:
            study.AddTable(spatial)
        return study

    @staticmethod
    def _create_spatial_sampling_table(record: ModsRecord) -> ArcTable | None:
        """``Spatial Sampling`` / ``Location`` from MODS geographic subjects (same target as Regal)."""
        places: list[ModsPlace] = []
        for place in record.places:
            if place.label not in {existing.label for existing in places}:
                places.append(place)
        if not places and not record.coordinates:
            return None
        table = ArcTable.init("Spatial Sampling")
        if places:
            table.AddColumn(
                CompositeHeader.parameter(OntologyAnnotation(name="Location")),
                [CompositeCell.term(ModsMapper._location_term(places))],
            )
        if record.coordinates:
            table.AddColumn(
                CompositeHeader.parameter(OntologyAnnotation(name="Coordinates")),
                [CompositeCell.term(OntologyAnnotation(name="; ".join(dict.fromkeys(record.coordinates))))],
            )
        return table

    @staticmethod
    def _location_term(places: list[ModsPlace]) -> OntologyAnnotation:
        # One cell holds one term: the URI is only a valid accession for a single place.
        if len(places) == 1:
            uri = places[0].uri
            # arctrl drops a term accession on RO-Crate export unless the term has a source.
            tsr = "GND" if uri and uri.startswith(_GND_URI_PREFIX) else None
            return OntologyAnnotation(name=places[0].label, tan=uri, tsr=tsr)
        return OntologyAnnotation(name=", ".join(place.label for place in places))

    def _map_assay(self, record: ModsRecord, context: MappingContext) -> ArcAssay:
        title = self._require_title(record)
        assay = ArcAssay.create(
            identifier=self._slug_identifier(title, fallback="mods_assay"),
            title=title,
            measurement_type=OntologyAnnotation(name="Data Collection"),
            technology_type=OntologyAnnotation(name="Data Repository"),
        )
        assay.TechnologyPlatform = OntologyAnnotation(name="MODS")
        table = self._create_assay_table(record, context)
        if table.ColumnCount:
            assay.AddTable(table)
        return assay

    @staticmethod
    def _require_title(record: ModsRecord) -> str:
        if record.title and record.title.strip():
            return record.title.strip()
        raise ValueError("MODS record has no title")

    def resolve_identifier(self, record: ModsRecord, context: MappingContext) -> str:
        """Prefer MyCoRe object id, then DOI, then source URL.

        Order matches #507 D3 / today's ``schema_org_general`` OpenAgrar path so existing
        ARC ids are updated in place instead of reminting from the DOI.
        """
        object_id = (context.harvest_source_id or "").strip() or (record.object_id or "").strip()
        if object_id:
            return self.sanitize_identifier(object_id)
        doi = normalize_doi(record.doi)
        if doi:
            return self.sanitize_identifier(doi)
        source = self._http_source_url(context.source_url)
        if source:
            return self.sanitize_identifier(source)
        raise ValueError(
            "MODS record has neither harvest_source_id/object id, DOI, nor source URL for Investigation.Identifier"
        )

    @classmethod
    def sanitize_identifier(cls, raw: str) -> str:
        """Make *raw* safe for arctrl ``Investigation.identifier``."""
        return sanitize_identifier(raw)

    @staticmethod
    def _slug_identifier(title: str, *, fallback: str) -> str:
        slug = to_identifier_slug(title)
        return slug or fallback

    @staticmethod
    def _http_source_url(value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        if text.startswith(("http://", "https://")):
            return text
        return None

    def _add_contacts(self, inv: ArcInvestigation, record: ModsRecord) -> None:
        for name in record.names:
            mapped = self._map_person(name)
            if mapped is not None:
                add_contact(inv, mapped, self._contact_role(name), match_name=True)

    @staticmethod
    def _contact_role(contact: ModsName) -> str:
        """Map MODS marcrelator codes to ARC contact roles for ``publication_authors``."""
        codes = {code.casefold() for code in contact.role_codes}
        if codes & _AUTHOR_ROLE_CODES or not codes:
            return "author"
        if codes & _CONTRIBUTOR_ROLE_CODES:
            return "contributor"
        return "author"

    @staticmethod
    def _map_person(contact: ModsName) -> Person | None:
        given = (contact.given or "").strip() or None
        family = (contact.family or "").strip() or None
        if given is None or family is None:
            display = (contact.display_form or "").strip()
            if not display:
                return None
            parts = split_display_name(display)
            given = parts.given
            family = parts.family or family
        if given is None:
            raise ValueError(
                "Person contact must have a non-empty given name"
                + f" (last_name={family!r}, display_form={contact.display_form!r})"
            )
        comments: list[Comment] = []
        if contact.gnd and contact.gnd.strip():
            comments.append(Comment.create("GND", contact.gnd.strip()))
        return Person.create(
            orcid=orcid_id(contact.orcid),
            last_name=family or "",
            first_name=given,
            affiliation=contact.affiliation or "",
            comments=comments or None,
        )

    def _add_publications(self, inv: ArcInvestigation, record: ModsRecord) -> None:
        doi = normalize_doi(record.doi)
        if doi is None:
            return
        inv.Publications.append(
            Publication.create(
                title=self._require_title(record),
                authors=publication_authors(inv),
                doi=doi,
            )
        )

    def _add_investigation_comments(
        self,
        inv: ArcInvestigation,
        record: ModsRecord,
        context: MappingContext,
    ) -> None:
        source = self._http_source_url(context.source_url)
        if source:
            inv.Comments.append(Comment.create("Source URL", source))
        if record.language and record.language.strip():
            inv.Comments.append(Comment.create("Language", record.language.strip()))
        # ``license_uri`` feeds ``ARC.License`` only (#674 / #672) — no Investigation Comment.
        add_keyword_comments(inv, subjects=[(label, None) for label in record.keywords])

    def _license(self, record: ModsRecord) -> License | None:
        return license_from_value(
            self._resolved_license_uri(record.license_uri),
            placeholders=self._placeholders,
            name=record.license_label,
        )

    @staticmethod
    def _resolved_license_uri(raw: str | None) -> str | None:
        """Map MyCoRe ``mir_licenses#…`` anchors to Creative Commons deed URLs when known."""
        if raw is None:
            return None
        text = raw.strip()
        if not text:
            return None
        fragment = text.rsplit("#", 1)[-1].strip().lower().replace("-", "_")
        mapped = _MIR_LICENSE_URLS.get(fragment)
        return mapped or text

    def _create_assay_table(self, record: ModsRecord, context: MappingContext) -> ArcTable:
        """Annotation table: source URI + metadata comments — no data-file Outputs."""
        source = self._http_source_url(context.source_url)
        table = ArcTable.init("Measurement")
        if source:
            table.AddColumn(
                CompositeHeader.output(IOType.of_string("URI")),
                [CompositeCell.free_text(source)],
            )
        # Licence is on ``ARC.License`` only (#674 / #672) — no Assay Comment [License].
        if record.datafile_names:
            table.AddColumn(
                CompositeHeader.comment("Datafile Name"),
                [CompositeCell.free_text("; ".join(record.datafile_names))],
            )
        return table
