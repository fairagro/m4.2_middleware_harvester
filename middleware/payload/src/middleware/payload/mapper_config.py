"""Repository-level mapper configuration models (type-as-key)."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Self, cast

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from middleware.payload.placeholders import PlaceholderConfig

DEFAULT_SPATIAL_EXTENT_MAX_CHARS = 15_000


class MapperType(StrEnum):
    """Registered vocabulary→ARC mapper types (shared DataMapper registry keys)."""

    schema_org_general = "schema_org_general"
    regal_general = "regal_general"
    inspire_general = "inspire_general"
    phenoroam_general = "phenoroam_general"
    ckanext_dcat = "ckanext_dcat"
    mods_general = "mods_general"


class IdentifierSource(StrEnum):
    """Where the ``schema_org_general`` mapper takes the Investigation identifier from."""

    source_url = "source_url"
    dataset_url = "dataset_url"


_MAPPER_TYPE_FIELDS = frozenset(member.value for member in MapperType)


class MapperTypeConfig(BaseModel):
    """Base for type-named mapper config children (may be empty)."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")


class SchemaOrgGeneralMapperConfig(MapperTypeConfig):
    """Type settings for ``schema_org_general``."""

    affiliation_from_street_address: Annotated[
        bool,
        Field(
            description=(
                "Use the first comma-separated segment of a structured PostalAddress's streetAddress as the "
                "Person's affiliation when the Person has no affiliation (e!DAL starts streetAddress with the "
                "institute). Off by default: for other RDIs a streetAddress is a street, not an institute."
            ),
        ),
    ] = False
    identifier_source: Annotated[
        IdentifierSource,
        Field(
            description=(
                "Where the Investigation identifier comes from. `source_url` (default): the sanitized discovery "
                "(sitemap) URL, as before. `dataset_url`: the page's own `url`, then `sameAs`, `@id`, DOI; the "
                "discovery URL is never used, so the id survives a change of sitemap URLs (e!DAL)."
            ),
        ),
    ] = IdentifierSource.source_url


class RegalGeneralMapperConfig(MapperTypeConfig):
    """Type settings for ``regal_general``."""

    resource_base_url: Annotated[
        HttpUrl | None,
        Field(
            description=(
                "Optional http(s) base URL for expanding compact Regal resource ids "
                "(e.g. `frl:123`) to absolute IRIs. When unset, callers may supply a "
                "derived fallback."
            ),
        ),
    ] = None

    @field_validator("resource_base_url", mode="before")
    @classmethod
    def _blank_url_as_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class InspireGeneralMapperConfig(MapperTypeConfig):
    """Type settings for ``inspire_general``."""

    individual_name_is_organisation: Annotated[
        bool,
        Field(
            description=(
                "Treat every ISO individualName as an organisation unit, not a person (e.g. DWD writes department "
                "names such as 'KU31 Agrarmeteorologie' there). Used by the INSPIRE mapper; no Person is emitted "
                "for such contacts."
            ),
        ),
    ] = False


class PhenoroamGeneralMapperConfig(MapperTypeConfig):
    """Type settings for ``phenoroam_general`` (none today)."""


class ModsGeneralMapperConfig(MapperTypeConfig):
    """Type settings for ``mods_general`` (none today)."""


class CkanextDcatMapperConfig(MapperTypeConfig):
    """Type settings for ``ckanext_dcat`` (catalog provenance is API ``known_rdis``)."""

    spatial_extent_max_chars: Annotated[
        int,
        Field(
            ge=1,
            description=(
                "Longest WKT geometry (in characters) copied into the 'Spatial Extent' comment; "
                "a longer one keeps the placeholder text and logs a WARNING."
            ),
        ),
    ] = DEFAULT_SPATIAL_EXTENT_MAX_CHARS


class MapperConfig(BaseModel):
    """Mapper selection beside the plugin key (type-as-key + shared siblings).

    Canonical form::

        mapper:
          placeholders: { … }
          regal_general:
            resource_base_url: …
    """

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    placeholders: Annotated[
        PlaceholderConfig,
        Field(
            description=(
                "Placeholder text this RDI writes instead of leaving a field empty; none by default. "
                "Used by linked-data mappers; INSPIRE repositories set inspire.placeholders."
            ),
        ),
    ] = PlaceholderConfig()
    schema_org_general: Annotated[
        SchemaOrgGeneralMapperConfig | None,
        Field(description="schema_org_general mapper settings."),
    ] = None
    regal_general: Annotated[
        RegalGeneralMapperConfig | None,
        Field(description="regal_general mapper settings."),
    ] = None
    inspire_general: Annotated[
        InspireGeneralMapperConfig | None,
        Field(description="inspire_general mapper settings."),
    ] = None
    phenoroam_general: Annotated[
        PhenoroamGeneralMapperConfig | None,
        Field(description="phenoroam_general mapper settings."),
    ] = None
    mods_general: Annotated[
        ModsGeneralMapperConfig | None,
        Field(description="mods_general mapper settings."),
    ] = None
    ckanext_dcat: Annotated[
        CkanextDcatMapperConfig | None,
        Field(description="ckanext_dcat mapper settings."),
    ] = None

    @model_validator(mode="after")
    def exactly_one_mapper_type(self) -> Self:
        """Require exactly one type-named mapper child."""
        set_fields = sorted(name for name in _MAPPER_TYPE_FIELDS if getattr(self, name, None) is not None)
        if len(set_fields) != 1:
            raise ValueError(
                f"mapper must set exactly one of {sorted(_MAPPER_TYPE_FIELDS)}; got: {set_fields or 'none'}"
            )
        return self

    @property
    def type(self) -> MapperType:
        """Active DataMapper registry key (single set type-named child)."""
        return MapperType(next(name for name in _MAPPER_TYPE_FIELDS if getattr(self, name, None) is not None))

    @property
    def type_config(self) -> MapperTypeConfig:
        """Config model for the active mapper type."""
        return cast(MapperTypeConfig, getattr(self, self.type.value))

    @property
    def resource_base_url(self) -> HttpUrl | None:
        """Regal resource base URL when active type is ``regal_general``."""
        if self.regal_general is None:
            return None
        return self.regal_general.resource_base_url

    @property
    def spatial_extent_max_chars(self) -> int:
        """WKT length cap for the DCAT-AP 'Spatial Extent' comment when active type is ``ckanext_dcat``."""
        if self.ckanext_dcat is None:
            return DEFAULT_SPATIAL_EXTENT_MAX_CHARS
        return self.ckanext_dcat.spatial_extent_max_chars

    @property
    def affiliation_from_street_address(self) -> bool:
        """Street-address affiliation flag when active type is ``schema_org_general``."""
        if self.schema_org_general is None:
            return False
        return self.schema_org_general.affiliation_from_street_address

    @property
    def identifier_source(self) -> IdentifierSource:
        """Identifier source when active type is ``schema_org_general``."""
        if self.schema_org_general is None:
            return IdentifierSource.source_url
        return self.schema_org_general.identifier_source

    @property
    def individual_name_is_organisation(self) -> bool:
        """INSPIRE individualName→organisation flag when active type is ``inspire_general``."""
        if self.inspire_general is None:
            return False
        return self.inspire_general.individual_name_is_organisation

    def normalize_resource_base_url(self) -> str | None:
        """Return a trailing-slash-normalized Regal resource base URL, or None."""
        if self.resource_base_url is None:
            return None
        return str(self.resource_base_url).rstrip("/") + "/"
