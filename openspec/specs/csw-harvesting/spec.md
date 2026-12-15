# CSW Harvesting

## Purpose

Query the Catalogue Service for Web (CSW) endpoints and parse ISO 19139 XML into the `InspireRecord` object.

## Requirements

### Requirement: Connect securely to the configured csw_url and retrieve all available…

The system SHALL connect securely to the configured `csw_url` and retrieve all available metadata records.

#### Scenario: Satisfies — Connect securely to the configured csw_url and retrieve all available…

- **WHEN** the conditions described by this requirement apply
- **THEN** Connect securely to the configured `csw_url` and retrieve all available metadata records

### Requirement: Support four mutually exclusive query modes per call:

The system SHALL support four mutually exclusive query modes per call:.

#### Scenario: Satisfies — Support four mutually exclusive query modes per call:

- **WHEN** the conditions described by this requirement apply
- **THEN** Support four mutually exclusive query modes per call:

### Requirement: For xml_query pagination, use config chunk_size as the page size…

The system SHALL use config `chunk_size` as the page size for `xml_query` pagination unless the XML root specifies a
valid `maxRecords` (> 0), which overrides `chunk_size` for the page size only.

#### Scenario: Satisfies — For xml_query pagination, use config chunk_size as the page size…

- **WHEN** the conditions described by this requirement apply
- **THEN** For `xml_query` pagination, use config `chunk_size` as the page size unless the XML root specifies a valid
  `maxRecords` (> 0), which overrides `chunk_size` for the page size only

### Requirement: For xml_query pagination, start at position 1 unless the XML…

The system SHALL start `xml_query` pagination at position 1 unless the XML root specifies a valid `startPosition` (≥ 1),
which is the initial page offset.

#### Scenario: Satisfies — For xml_query pagination, start at position 1 unless the XML…

- **WHEN** the conditions described by this requirement apply
- **THEN** For `xml_query` pagination, start at position 1 unless the XML root specifies a valid `startPosition` (≥ 1),
  which is the initial page offset

### Requirement: Cap the total number of harvested records with config max_records…

The system SHALL cap the total number of harvested records with config `max_records` when set (all query modes); do not
treat XML `maxRecords` as a harvest-wide limit.

#### Scenario: Satisfies — Cap the total number of harvested records with config max_records…

- **WHEN** the conditions described by this requirement apply
- **THEN** Cap the total number of harvested records with config `max_records` when set (all query modes); do not treat
  XML `maxRecords` as a harvest-wide limit

### Requirement: Enforce mutual exclusion: activating more than one query mode (combining…

The system SHALL enforce mutual exclusion: activating more than one query mode (combining call-site arguments with
Config defaults) must raise `ValueError` immediately, before any network call.

#### Scenario: Satisfies — Enforce mutual exclusion: activating more than one query mode (combining…

- **WHEN** the conditions described by this requirement apply
- **THEN** Enforce mutual exclusion: activating more than one query mode (combining call-site arguments with Config
  defaults) must raise `ValueError` immediately, before any network call

### Requirement: Parse each ISO 19139 batch and yield RecordProcessingError for every…

The system SHALL parse each ISO 19139 batch and yield `RecordProcessingError` for every record whose XML cannot be
parsed, using the ISO identifier where available.

#### Scenario: Satisfies — Parse each ISO 19139 batch and yield RecordProcessingError for every…

- **WHEN** the conditions described by this requirement apply
- **THEN** Parse each ISO 19139 batch and yield `RecordProcessingError` for every record whose XML cannot be parsed,
  using the ISO identifier where available

### Requirement: If and only if a batch contains ISO records without…

The system SHALL ensure that if and only if a batch contains ISO records without a usable identifier (absent or
`owslib_random_*`), fetch the corresponding Dublin Core batch to obtain stable identifiers for those records.

#### Scenario: Satisfies — If and only if a batch contains ISO records without…

- **WHEN** the conditions described by this requirement apply
- **THEN** If and only if a batch contains ISO records without a usable identifier (absent or `owslib_random_*`), fetch
  the corresponding Dublin Core batch to obtain stable identifiers for those records

### Requirement: Match DC identifiers to identifier-less ISO parse errors by associating…

The system SHALL match DC identifiers to identifier-less ISO parse errors by associating the remaining (unmatched) DC
identifiers with failed ISO records in positional order.

#### Scenario: Satisfies — Match DC identifiers to identifier-less ISO parse errors by associating…

- **WHEN** the conditions described by this requirement apply
- **THEN** Match DC identifiers to identifier-less ISO parse errors by associating the remaining (unmatched) DC
  identifiers with failed ISO records in positional order

### Requirement: Yield a RecordProcessingError for each unmatched DC identifier so that…

The system SHALL yield a `RecordProcessingError` for each unmatched DC identifier so that the harvest report can
attribute errors to a specific source record.

#### Scenario: Satisfies — Yield a RecordProcessingError for each unmatched DC identifier so that…

- **WHEN** the conditions described by this requirement apply
- **THEN** Yield a `RecordProcessingError` for each unmatched DC identifier so that the harvest report can attribute
  errors to a specific source record

### Requirement: Edge case — - ISO records with a valid identifier parse fine

The system SHALL handle this edge case: when - ISO records with a valid identifier parse fine, then DC is never fetched
for that batch. - A batch is completely identifier-less (all records empty/broken) → DC batch fetched; all DC
identifiers treated as failed records. - DC batch itself fails (network error) → log warning; ISO parse errors are
reported without identifiers (message includes position in batch). - Broken XML responses or invalid attribute access →
yield `RecordProcessingError`, continue iteration. - `fes_constraints` has no Config-level equivalent because OWSLib
`OgcExpression` objects are runtime-only and not YAML-serializable; it can only be supplied at call time. - An XML query
with an encoding declaration must be converted to `bytes` before being passed to OWSLib to avoid an lxml
`Unicode strings with encoding declaration` error. - `xml_query` whose root is not CSW 2.0.2 `GetRecords` in the CSW
namespace (wrong element, nested, unnamespaced, or non-CSW namespace) → raise `ValueError` before any network call. -
`xml_query` with invalid / non-positive `maxRecords` or `startPosition` → ignore that attribute, log a warning, and fall
back to config / default (same as if omitted). - `xml_query` plus config `max_records=N` → stop after N successfully
counted records across pages (same semantics as CQL/standard); the final page is truncated so the success yield count
does not exceed N, while `RecordProcessingError` items from that page are still yielded. - Operator sets XML
`maxRecords="10"` and config `chunk_size=50` → each page requests 10 records; harvest continues across pages until
exhausted or `max_records` stops it. - `xml_query` with a non-ISO `outputSchema` → override to ISO 19139 (`gmd`) on each
ISO request copy (warned once at prepare); the shared template is not mutated; Dublin Core fallback still switches
schema on its own copy.

#### Scenario: Edge case — - ISO records with a valid identifier parse fine

- **WHEN** - ISO records with a valid identifier parse fine
- **THEN** DC is never fetched for that batch. - A batch is completely identifier-less (all records empty/broken) → DC
  batch fetched; all DC identifiers treated as failed records. - DC batch itself fails (network error) → log warning;
  ISO parse errors are reported without identifiers (message includes position in batch). - Broken XML responses or
  invalid attribute access → yield `RecordProcessingError`, continue iteration. - `fes_constraints` has no Config-level
  equivalent because OWSLib `OgcExpression` objects are runtime-only and not YAML-serializable; it can only be supplied
  at call time. - An XML query with an encoding declaration must be converted to `bytes` before being passed to OWSLib
  to avoid an lxml `Unicode strings with encoding declaration` error. - `xml_query` whose root is not CSW 2.0.2
  `GetRecords` in the CSW namespace (wrong element, nested, unnamespaced, or non-CSW namespace) → raise `ValueError`
  before any network call. - `xml_query` with invalid / non-positive `maxRecords` or `startPosition` → ignore that
  attribute, log a warning, and fall back to config / default (same as if omitted). - `xml_query` plus config
  `max_records=N` → stop after N successfully counted records across pages (same semantics as CQL/standard); the final
  page is truncated so the success yield count does not exceed N, while `RecordProcessingError` items from that page are
  still yielded. - Operator sets XML `maxRecords="10"` and config `chunk_size=50` → each page requests 10 records;
  harvest continues across pages until exhausted or `max_records` stops it. - `xml_query` with a non-ISO `outputSchema`
  → override to ISO 19139 (`gmd`) on each ISO request copy (warned once at prepare); the shared template is not mutated;
  Dublin Core fallback still switches schema on its own copy

### Requirement: Clamp request page size to advertised MaxRecordDefault when lower

The system SHALL inspect the `MaxRecordDefault` constraint from the CSW `GetCapabilities` response after connecting.
When the advertised value is a positive integer **below** the effective page size for subsequent GetRecords paging, the
system SHALL use the advertised value as `maxRecords` (clamp down only; never raise the configured size when the advert
is higher). The effective page size is config `chunk_size`, or — for `xml_query` — a valid XML root `maxRecords` (> 0)
when that override applies; the clamp SHALL apply after that override is resolved. The system SHALL log at most one INFO
naming both the advertised value and the pre-clamp page size when a clamp occurs, SHALL NOT emit a WARNING for this
mismatch, and SHALL stay silent when the constraint is absent or not a positive integer.

#### Scenario: Server advertises a cap below the configured chunk_size

- **WHEN** the endpoint advertises `MaxRecordDefault = 10` and `chunk_size` is 50
- **THEN** request `maxRecords=10` per page for subsequent GetRecords paging
- **AND** log one INFO naming both 10 and 50 and that the page size was clamped (when the effective request page size is
  first reduced)
- **AND** still harvest every record, paginating on the response's `nextrecord` / `returned`

#### Scenario: XML maxRecords above the advert is also clamped

- **WHEN** the endpoint advertises `MaxRecordDefault = 10` and `xml_query` specifies `maxRecords="50"`
- **THEN** each page requests `maxRecords=10`
- **AND** at most one INFO describes the clamp

#### Scenario: Effective page size already at or below the advert

- **WHEN** the endpoint advertises `MaxRecordDefault = 100` and `chunk_size` is 50
- **THEN** request `maxRecords=50` per page
- **AND** log no page-cap clamp message

#### Scenario: XML maxRecords already below the advert

- **WHEN** the endpoint advertises `MaxRecordDefault = 10` and `xml_query` specifies `maxRecords="7"`
- **THEN** each page requests `maxRecords=7`
- **AND** log no page-cap clamp message

#### Scenario: Constraint is absent or unparsable

- **WHEN** `GetCapabilities` omits `MaxRecordDefault`, or advertises a non-numeric or non-positive value
- **THEN** use the configured effective page size without clamping
- **AND** log no page-cap clamp message
- **AND** connect successfully

### Requirement: CSW response body size limiting is out of scope without owned HTTP transport

The system SHALL NOT claim HTTP response body size limiting for the INSPIRE CSW / OWSLib path in this change. OWSLib
uses `requests` without a harvester-owned session (CSW HTTP pooling deferred — see related work on #355). Body-size
limiting for CSW MUST wait until the harvester owns the CSW HTTP transport, or a separate follow-up must document an
alternative. Value bounds on parsed `InspireRecord` remain unchanged and do not replace transport-level body caps.

#### Scenario: Spec does not require CSW body cap yet

- **WHEN** operators configure INSPIRE CSW harvesting
- **THEN** this capability does not require `max_response_body_bytes` enforcement on OWSLib GetRecords responses

### Requirement: IsoParser MUST extract MI_AcquisitionInformation into InspireRecord

When OWSLib exposes `MD_Metadata.acquisition` as `MI_AcquisitionInformation`, the system MUST populate
`InspireRecord.acquisition_information` with each platform that has at least one non-empty identifier or description,
and with each nested instrument that has at least one non-empty identifier or type. Empty names MUST be omitted.
Platforms with neither label nor any kept instrument MUST be omitted. When `acquisition` is missing or yields no kept
platforms, `acquisition_information` MUST be absent or empty per the model default. Existing `inspire-value-bounds` MUST
apply unchanged. Operation/event metadata is not required by this requirement.

#### Scenario: Platform and instrument labels are retained

- **WHEN** `iso.acquisition` has one platform with description `Sentinel-2` and one instrument with type `MSI`
- **THEN** `InspireRecord.acquisition_information` MUST contain that platform and instrument with those values

#### Scenario: Missing acquisition stays empty

- **WHEN** `iso.acquisition` is missing or `None`
- **THEN** `InspireRecord.acquisition_information` MUST be empty / default (no platforms)

### Requirement: IsoParser MUST extract keyword terms from OWSLib MD_Keywords

When parsing ISO 19139 identification metadata into `InspireRecord`, the system MUST populate `InspireRecord.keywords`
with one term per non-empty keyword name from each OWSLib `MD_Keywords` entry on `identification.keywords`. Each term
MUST carry the keyword **name**, and MUST carry the keyword **url** when OWSLib exposes a non-empty `gmx:Anchor`
`xlink:href` on that keyword, and MUST carry the group's thesaurus **title** when present (`thesaurus['title']` or an
equivalent string). Plain `str` list items MUST be accepted as name-only terms. Empty names MUST be omitted. Existing
`inspire-value-bounds` list, string, and URL limits MUST continue to apply unchanged (fail the record on violation; do
not silently truncate). Keyword type and thesaurus URL/date are not required by this requirement.

#### Scenario: MD_Keywords with names, URL, and thesaurus title

- **WHEN** `identification.keywords` is one `MD_Keywords` group with thesaurus title `AGROVOC Keywords` and nested
  keywords `crop rotation` (no URL) and `Germany` with URL `http://example.org/agrovoc/germany`
- **THEN** `InspireRecord.keywords` MUST contain two terms with those names, both with thesaurus `AGROVOC Keywords`, and
  only the second term with that URL

#### Scenario: Plain string keywords become name-only terms

- **WHEN** `identification.keywords` is a list of strings `["a", "b"]`
- **THEN** `InspireRecord.keywords` MUST be two name-only terms `a` and `b` (no url, no thesaurus)

#### Scenario: Empty keyword list stays empty

- **WHEN** `identification.keywords` is missing or empty
- **THEN** `InspireRecord.keywords` MUST be an empty list

### Requirement: Bound the CSW response body size

The `inspire` plugin `Config` MUST provide `max_response_body_bytes` with an explicit default of `33554432` (32 MiB) and
`ge=1`; there MUST NOT be a hidden fallback outside the field. The system MUST fail a CSW HTTP call (GetCapabilities or
GetRecords) with the shared body-too-large error when its `Content-Length` is greater than the limit, or when the
decoded body streamed so far exceeds the limit, and MUST NOT retry the call because of that. The limit MUST apply only
to the calls made by that CSW client.

#### Scenario: Default is 32 MiB

- **WHEN** `inspire` omits `max_response_body_bytes`
- **THEN** the effective limit is `33554432` bytes

#### Scenario: Oversized GetRecords response

- **WHEN** a GetRecords response streams more than `max_response_body_bytes` bytes
- **THEN** the call fails with a body-too-large error and no record of that page is parsed

#### Scenario: Compressed body that expands past the limit

- **WHEN** a gzip response is smaller than the limit on the wire but larger decoded
- **THEN** the call fails with a body-too-large error

#### Scenario: Body within the limit

- **WHEN** a CSW response body is not larger than `max_response_body_bytes`
- **THEN** the response is parsed as before

### Requirement: IsoParser MUST parse ISO records without a geographic extent

When an ISO 19139 record's identification has no `gmd:extent` (OWSLib then never sets `MD_DataIdentification.bbox`),
`IsoParser` MUST produce an `InspireRecord` with no `spatial_extent` instead of failing the record. A record with a
bounding box MUST keep its four-value `spatial_extent` unchanged.

#### Scenario: Record without gmd:extent parses with no spatial extent

- **WHEN** an ISO 19139 record whose identification has no `gmd:extent` is parsed through OWSLib `MD_Metadata`
- **THEN** `IsoParser` MUST return an `InspireRecord` whose `spatial_extent` is absent
- **AND** no `RecordProcessingError` MUST be raised for the missing extent

#### Scenario: Record with a bounding box keeps its extent

- **WHEN** an ISO 19139 record has a `gmd:EX_GeographicBoundingBox` with west 10.0, east 11.0, south 48.0, north 49.0
- **THEN** `spatial_extent` MUST be `[10.0, 48.0, 11.0, 49.0]`
