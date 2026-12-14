"""ISO 19139 record parser for INSPIRE metadata.

The parser only extracts and type-guards values; bounding and codelist checks are
validation on `InspireRecord` (see `middleware.payload.inspire.models`). Nested entries are
built as dicts so the `IsoParserConfig` settings (`value_bounds`, `placeholders`) reach
their validators through the validation context.
"""

import logging
from typing import Any, cast

from owslib.iso import MD_DataIdentification, MD_Metadata  # type: ignore[import-untyped]

from middleware.inspire.config import IsoParserConfig
from middleware.inspire.errors import SemanticError
from middleware.payload.inspire.models import InspireRecord, validation_context

logger = logging.getLogger(__name__)

# Raw field values for a nested model (Contact, OnlineResource, ...), validated by InspireRecord.
type _Data = dict[str, Any]


class IsoParser:
    """Parser for OWSLib MD_Metadata objects into InspireRecord domain objects."""

    def __init__(self, config: IsoParserConfig) -> None:
        """Initialize with the limits enforced and the RDI's placeholders dropped when validating records."""
        self._context = validation_context(config.value_bounds, config.placeholders)

    def parse_record(self, iso: MD_Metadata, record_uuid: str) -> InspireRecord:
        """Parse an OWSLib MD_Metadata object into an InspireRecord.

        Raises:
            SemanticError: a mandatory element is missing.
            pydantic.ValidationError: a value violates ``Config.value_bounds``, a codelist or a format.
        """
        # Ensure identifier is always an actual string from ISO metadata
        if not iso.identifier or not isinstance(iso.identifier, str):
            raise SemanticError(f"Record {record_uuid} is missing a valid identifier (gmd:fileIdentifier).")

        identification = self._extract_identification(iso)

        data: _Data = {
            # Core identification (existing fields)
            "identifier": iso.identifier,
            "title": self._extract_title(identification),
            "abstract": self._extract_abstract(identification),
            "date_stamp": iso.datestamp,
            "keywords": self._extract_keywords(identification),
            "topic_categories": self._extract_identification_list("topiccategory", identification),
            "contacts": self._extract_contacts(iso),
            "lineage": self._extract_lineage(iso),
            "spatial_extent": self._extract_spatial_extent(iso),
            "temporal_extent": self._extract_temporal_extent(iso),
            "constraints": self._extract_constraints(iso),
            # Metadata-level fields (new)
            "parent_identifier": getattr(iso, "parentidentifier", None),
            "language": getattr(iso, "language", None) or getattr(iso, "languagecode", None),
            "charset": getattr(iso, "charset", None),
            "hierarchy": getattr(iso, "hierarchy", None),
            "metadata_standard_name": getattr(iso, "stdname", None),
            "metadata_standard_version": getattr(iso, "stdver", None),
            "dataset_uri": getattr(iso, "dataseturi", None),
            # Identification - Core (new)
            "alternate_title": self._extract_identification_str("alternatetitle", identification),
            "resource_identifiers": self._extract_resource_identifiers(identification),
            "edition": self._extract_identification_str("edition", identification),
            "purpose": self._extract_identification_str("purpose", identification),
            "status": self._extract_identification_str("status", identification),
            "resource_language": self._extract_resource_language(identification),
            "graphic_overviews": self._extract_graphic_overviews(identification),
            # Identification - Dates (new)
            "dates": self._extract_dates(identification),
            # Identification - Resolution (new)
            "spatial_resolution_denominators": self._extract_resolution_denominators(identification),
            "spatial_resolution_distances": self._extract_resolution_distances(identification),
            # Identification - Contacts by role (new)
            "creators": self._extract_contacts_by_role(identification, "originator"),
            "publishers": self._extract_contacts_by_role(identification, "publisher"),
            "contributors": self._extract_contacts_by_role(identification, "author"),
            # Constraints (detailed, new)
            "access_constraints": self._extract_access_constraints(identification),
            "use_constraints": self._extract_use_constraints(identification),
            "classification": self._extract_classification(identification),
            "other_constraints": self._extract_other_constraints(identification),
            "other_constraints_url": self._extract_other_constraints_url(identification),
            # Distribution (new)
            "distribution_formats": self._extract_distribution_formats(iso),
            "online_resources": self._extract_online_resources(iso),
            # Data Quality (new)
            "conformance_results": self._extract_conformance_results(iso),
            "lineage_url": self._extract_lineage_url(iso),
            # Reference System (new)
            "reference_systems": self._extract_reference_systems(iso),
            # Supplemental (new)
            "supplemental_information": self._extract_identification_str("supplementalinformation", identification),
            # ISO 19115-2 acquisition
            "acquisition_information": self._extract_acquisition_information(iso),
        }
        return InspireRecord.model_validate(data, context=self._context)

    @staticmethod
    def _extract_identification(iso: MD_Metadata) -> MD_DataIdentification | None:
        """Extract identification info from ISO record."""
        if isinstance(iso.identification, list) and iso.identification:
            return cast(MD_DataIdentification, iso.identification[0])
        elif iso.identification:
            return cast(MD_DataIdentification, iso.identification)
        return None

    @staticmethod
    def _extract_title(identification: MD_DataIdentification | None) -> str:
        """Extract title from ISO record."""
        if identification is None or getattr(identification, "title", None) is None:
            raise SemanticError("Record is missing a title in its identification section.")
        if not isinstance(identification.title, str):
            raise SemanticError("Record title is not a string.")
        return identification.title

    @staticmethod
    def _extract_abstract(identification: MD_DataIdentification | None) -> str:
        """Extract abstract from ISO record."""
        if identification is None or getattr(identification, "abstract", None) is None:
            raise SemanticError("Record is missing an abstract in its identification section.")
        if not isinstance(identification.abstract, str):
            raise SemanticError("Record abstract is not a string.")
        return identification.abstract

    @staticmethod
    def _extract_identification_str(item: str, identification: MD_DataIdentification | None) -> str | None:
        """Extract a string attribute from ISO record."""
        if identification is None:
            return None
        value = getattr(identification, item, None)
        # Ensure we only return actual strings, not MagicMock or other objects
        if value and isinstance(value, str):
            return value
        return None

    @staticmethod
    def _extract_identification_list(item: str, identification: MD_DataIdentification | None) -> list[str]:
        """Extract a list attribute from ISO record."""
        result: list[str] = []
        if identification is None:
            return result
        if hasattr(identification, item):
            attr = getattr(identification, item)
            if isinstance(attr, list):
                result.extend([str(i) for i in attr if isinstance(i, str)])
            elif isinstance(attr, str):
                result.append(attr)
        return result

    @staticmethod
    def _thesaurus_title(group: object) -> str | None:
        thesaurus = getattr(group, "thesaurus", None)
        if isinstance(thesaurus, str) and thesaurus:
            return thesaurus
        if isinstance(thesaurus, dict):
            title = thesaurus.get("title")
            if isinstance(title, str) and title:
                return title
        return None

    @classmethod
    def _keyword_terms_from_group(cls, group: object) -> list[_Data]:
        """Return keyword term dicts from one OWSLib ``MD_Keywords`` group."""
        nested = getattr(group, "keywords", None)
        if not isinstance(nested, list):
            return []
        thesaurus = cls._thesaurus_title(group)
        terms: list[_Data] = []
        for keyword in nested:
            name = getattr(keyword, "name", None)
            if not isinstance(name, str) or not name:
                continue
            term: _Data = {"name": name}
            url = getattr(keyword, "url", None)
            if isinstance(url, str) and url.strip():
                term["url"] = url.strip()
            if thesaurus is not None:
                term["thesaurus"] = thesaurus
            terms.append(term)
        return terms

    @classmethod
    def _extract_keywords(cls, identification: MD_DataIdentification | None) -> list[_Data]:
        """Extract keyword terms from plain strings or OWSLib ``MD_Keywords`` groups.

        Live CSW ``identification.keywords`` is a list of ``MD_Keywords``; each holds
        ``Keyword`` objects with ``.name`` / optional ``.url``. Plain ``str`` items become
        name-only terms. Per-term ARC Comments remain #603 — this only preserves source facts.
        """
        if identification is None:
            return []
        attr = getattr(identification, "keywords", None)
        if isinstance(attr, str):
            return [{"name": attr}] if attr else []
        if not isinstance(attr, list):
            return []
        result: list[_Data] = []
        for item in attr:
            if isinstance(item, str):
                if item:
                    result.append({"name": item})
            else:
                result.extend(cls._keyword_terms_from_group(item))
        return result

    def _extract_contacts(self, iso: MD_Metadata) -> list[_Data]:
        """Extract contacts from ISO record."""
        contacts = []
        if iso.contact:
            contacts.extend(self._format_contacts(iso.contact, "metadata"))
        identification = self._extract_identification(iso)
        if identification and identification.contact:
            contacts.extend(self._format_contacts(identification.contact, "resource"))
        return contacts

    @staticmethod
    def _format_contacts(contact_list: list, contact_type: str) -> list[_Data]:
        """Format contact list."""
        return [
            {
                "name": c.name,
                "organization": c.organization,
                "email": c.email,
                "role": c.role,
                "type": contact_type,
            }
            for c in contact_list
        ]

    @staticmethod
    def _extract_lineage(iso: MD_Metadata) -> str | None:
        """Extract lineage from ISO record."""
        if iso.dataquality and iso.dataquality.lineage:
            lineage = iso.dataquality.lineage
            if isinstance(lineage, str):
                return lineage
            if hasattr(lineage, "statement"):
                statement = lineage.statement
                return statement if isinstance(statement, str) else None
        return None

    def _extract_spatial_extent(self, iso: MD_Metadata) -> list[float] | None:
        """Extract spatial extent from ISO record."""
        identification = self._extract_identification(iso)
        # OWSLib only sets ``bbox`` when the record has a ``gmd:extent``.
        bbox = getattr(identification, "bbox", None)
        if bbox:
            if bbox and all(hasattr(bbox, attr) for attr in ["minx", "miny", "maxx", "maxy"]):
                try:
                    minx = getattr(bbox, "minx", None)
                    miny = getattr(bbox, "miny", None)
                    maxx = getattr(bbox, "maxx", None)
                    maxy = getattr(bbox, "maxy", None)
                    if all(v is not None for v in [minx, miny, maxx, maxy]):
                        return [
                            float(cast(float, minx)),
                            float(cast(float, miny)),
                            float(cast(float, maxx)),
                            float(cast(float, maxy)),
                        ]
                except (ValueError, TypeError):
                    return None
        return None

    def _extract_temporal_extent(self, iso: MD_Metadata) -> tuple[str | None, str | None] | None:
        """Extract temporal extent from ISO record."""
        identification = self._extract_identification(iso)
        if identification and hasattr(identification, "temporalextent_start") and identification.temporalextent_start:
            return (identification.temporalextent_start, getattr(identification, "temporalextent_end", None))
        return None

    def _extract_constraints(self, iso: MD_Metadata) -> list[str]:
        """Extract constraints from ISO record."""
        constraints = []
        identification = self._extract_identification(iso)
        if identification:
            # Check for resourceconstraint (singular) which is the standard OWSLib attribute
            resource_constraints = getattr(identification, "resourceconstraint", None)
            if resource_constraints:
                if isinstance(resource_constraints, list):
                    for c in resource_constraints:
                        if hasattr(c, "use_limitation") and c.use_limitation:
                            constraints.extend(c.use_limitation)
                elif hasattr(resource_constraints, "use_limitation") and resource_constraints.use_limitation:
                    constraints.extend(resource_constraints.use_limitation)
        return constraints

    # === Extended INSPIRE Field Extraction ===

    @staticmethod
    def _extract_resource_identifiers(identification: MD_DataIdentification | None) -> list[_Data]:
        """Extract resource identifiers (DOI, ISBN, etc.) from citation/identifier."""
        identifiers: list[_Data] = []
        if identification is None:
            return identifiers

        # uricode and uricodespace are lists in OWSLib
        uricode_list = getattr(identification, "uricode", [])
        uricodespace_list = getattr(identification, "uricodespace", [])

        # Zip them together, padding shorter list with None
        max_len = max(len(uricode_list), len(uricodespace_list))
        for i in range(max_len):
            code = uricode_list[i] if i < len(uricode_list) else None
            codespace = uricodespace_list[i] if i < len(uricodespace_list) else None
            if code:
                # A code written as a URL is also exposed as `url` (then validated like any URL).
                identifiers.append({"code": code, "codespace": codespace, "url": code if "://" in code else None})
        return identifiers

    @staticmethod
    def _extract_dates(identification: MD_DataIdentification | None) -> list[_Data]:
        """Extract citation dates with types (creation, publication, revision)."""
        dates: list[_Data] = []
        if identification is None:
            return dates

        ci_dates = getattr(identification, "date", [])
        for ci_date in ci_dates:
            if hasattr(ci_date, "date") and hasattr(ci_date, "type"):
                dates.append({"date": ci_date.date, "datetype": ci_date.type})
        return dates

    @staticmethod
    def _extract_resource_language(identification: MD_DataIdentification | None) -> list[str]:
        """Extract resource language(s)."""
        langs: list[str] = []
        if identification is None:
            return langs

        # OWSLib has both resourcelanguage and resourcelanguagecode
        langs.extend(getattr(identification, "resourcelanguagecode", []))
        langs.extend(getattr(identification, "resourcelanguage", []))
        return [lang for lang in langs if lang]  # Filter out None/empty

    @staticmethod
    def _extract_graphic_overviews(identification: MD_DataIdentification | None) -> list[str]:
        """Extract thumbnail/preview image URLs."""
        if identification is None:
            return []
        urls = getattr(identification, "graphicoverview", [])
        return [str(u) for u in urls if u]

    @staticmethod
    def _extract_resolution_denominators(identification: MD_DataIdentification | None) -> list[object]:
        """Extract spatial resolution as scale denominators (converted to int by validation)."""
        if identification is None:
            return []
        denoms = getattr(identification, "denominators", [])
        return [d for d in denoms if d]

    @staticmethod
    def _extract_resolution_distances(identification: MD_DataIdentification | None) -> list[_Data]:
        """Extract spatial resolution as distances with units."""
        if identification is None:
            return []

        distances: list[_Data] = []
        distance_vals = getattr(identification, "distance", [])
        uom_vals = getattr(identification, "uom", [])

        for i, dist in enumerate(distance_vals):
            uom = uom_vals[i] if i < len(uom_vals) else "m"
            if dist:
                # Raw value: SpatialResolutionDistance validation rejects non-numeric distances.
                distances.append({"value": dist, "uom": uom or "m"})
        return distances

    def _extract_contacts_by_role(self, identification: MD_DataIdentification | None, role_name: str) -> list[_Data]:
        """Extract contacts filtered by specific role."""
        if identification is None:
            return []

        # Get role-specific lists from OWSLib
        if role_name == "originator":
            contact_list = getattr(identification, "creator", [])
        elif role_name == "publisher":
            contact_list = getattr(identification, "publisher", [])
        elif role_name == "author":
            contact_list = getattr(identification, "contributor", [])
        else:
            return []

        return self._format_contacts(contact_list, "resource")

    @staticmethod
    def _extract_access_constraints(identification: MD_DataIdentification | None) -> list[str]:
        """Extract access constraints."""
        if identification is None:
            return []
        constraints = getattr(identification, "accessconstraints", [])
        return [str(c) for c in constraints if c]

    @staticmethod
    def _extract_use_constraints(identification: MD_DataIdentification | None) -> list[str]:
        """Extract use constraints."""
        if identification is None:
            return []
        constraints = getattr(identification, "useconstraints", [])
        return [str(c) for c in constraints if c]

    @staticmethod
    def _extract_classification(identification: MD_DataIdentification | None) -> list[str]:
        """Extract classification constraints."""
        if identification is None:
            return []
        constraints = getattr(identification, "classification", [])
        return [str(c) for c in constraints if c]

    @staticmethod
    def _extract_other_constraints(identification: MD_DataIdentification | None) -> list[str]:
        """Extract other constraints text."""
        if identification is None:
            return []
        constraints = getattr(identification, "otherconstraints", [])
        return [str(c) for c in constraints if c]

    @staticmethod
    def _extract_other_constraints_url(identification: MD_DataIdentification | None) -> list[str]:
        """Extract other constraints URLs."""
        if identification is None:
            return []
        urls = getattr(identification, "otherconstraints_url", [])
        return [str(u) for u in urls if u]

    @staticmethod
    def _extract_distribution_formats(iso: MD_Metadata) -> list[_Data]:
        """Extract distribution format information."""
        dist = getattr(iso, "distribution", None)
        if dist is None or not (hasattr(dist, "format") and dist.format):
            return []
        return [
            {
                "name": dist.format,
                "version": getattr(dist, "version", None),
                "specification": getattr(dist, "specification", None),
                "name_url": getattr(dist, "format_url", None),
                "version_url": getattr(dist, "version_url", None),
                "specification_url": getattr(dist, "specification_url", None),
            }
        ]

    @staticmethod
    def _nonempty_str(value: object) -> str | None:
        return value if isinstance(value, str) and value else None

    @classmethod
    def _extract_acquisition_instruments(cls, platform: object) -> list[_Data]:
        nested = getattr(platform, "instruments", None)
        if not isinstance(nested, list):
            return []
        instruments: list[_Data] = []
        for instrument in nested:
            identifier = cls._nonempty_str(getattr(instrument, "identifier", None))
            instrument_type = cls._nonempty_str(getattr(instrument, "type", None))
            if identifier is None and instrument_type is None:
                continue
            term: _Data = {}
            if identifier is not None:
                term["identifier"] = identifier
            if instrument_type is not None:
                term["instrument_type"] = instrument_type
            instruments.append(term)
        return instruments

    @classmethod
    def _extract_acquisition_information(cls, iso: MD_Metadata) -> _Data:
        """Extract slim ``MI_AcquisitionInformation`` (platforms / instruments)."""
        acquisition = getattr(iso, "acquisition", None)
        platforms_attr = getattr(acquisition, "platforms", None) if acquisition is not None else None
        if not isinstance(platforms_attr, list):
            return {"platforms": []}
        platforms: list[_Data] = []
        for platform in platforms_attr:
            identifier = cls._nonempty_str(getattr(platform, "identifier", None))
            description = cls._nonempty_str(getattr(platform, "description", None))
            instruments = cls._extract_acquisition_instruments(platform)
            if identifier is None and description is None and not instruments:
                continue
            entry: _Data = {"instruments": instruments}
            if identifier is not None:
                entry["identifier"] = identifier
            if description is not None:
                entry["description"] = description
            platforms.append(entry)
        return {"platforms": platforms}

    @staticmethod
    def _extract_online_resources(iso: MD_Metadata) -> list[_Data]:
        """Extract online resources (download links, service endpoints)."""
        dist = getattr(iso, "distribution", None)
        if dist is None:
            return []

        online_list = getattr(dist, "online", [])
        return [
            {
                "url": ol.url,
                "protocol": getattr(ol, "protocol", None),
                "protocol_url": getattr(ol, "protocol_url", None),
                "name": getattr(ol, "name", None),
                "name_url": getattr(ol, "name_url", None),
                "description": getattr(ol, "description", None),
                "description_url": getattr(ol, "description_url", None),
                "function": getattr(ol, "function", None),
            }
            for ol in online_list
            if hasattr(ol, "url") and ol.url
        ]

    @staticmethod
    def _extract_conformance_results(iso: MD_Metadata) -> list[_Data]:
        """Extract data quality conformance results."""
        results: list[_Data] = []
        dq = getattr(iso, "dataquality", None)
        if dq is None:
            return results

        titles = getattr(dq, "conformancetitle", [])
        title_urls = getattr(dq, "conformancetitle_url", [])
        dates = getattr(dq, "conformancedate", [])
        datetypes = getattr(dq, "conformancedatetype", [])
        degrees = getattr(dq, "conformancedegree", [])

        max_len = max(len(titles), len(dates), len(degrees)) if titles or dates or degrees else 0
        for i in range(max_len):
            title = titles[i] if i < len(titles) else None
            if title:
                results.append({
                    "specification_title": title,
                    "specification_title_url": title_urls[i] if i < len(title_urls) else None,
                    "specification_date": dates[i] if i < len(dates) else None,
                    "specification_datetype": datetypes[i] if i < len(datetypes) else None,
                    "degree": degrees[i] if i < len(degrees) else None,
                })
        return results

    @staticmethod
    def _extract_lineage_url(iso: MD_Metadata) -> str | None:
        """Extract lineage URL if lineage uses gmx:Anchor."""
        dq = getattr(iso, "dataquality", None)
        if dq is None:
            return None
        value = getattr(dq, "lineage_url", None)
        # Ensure we only return actual strings, not MagicMock or other objects
        if value and isinstance(value, str):
            return value
        return None

    @staticmethod
    def _extract_reference_systems(iso: MD_Metadata) -> list[_Data]:
        """Extract coordinate reference system(s)."""
        rs = getattr(iso, "referencesystem", None)
        if rs is None or not (hasattr(rs, "code") and rs.code):
            return []
        return [
            {
                "code": rs.code,
                "code_url": getattr(rs, "code_url", None),
                "codespace": getattr(rs, "codeSpace", None),
                "codespace_url": getattr(rs, "codeSpace_url", None),
                "version": getattr(rs, "version", None),
                "version_url": getattr(rs, "version_url", None),
            }
        ]
