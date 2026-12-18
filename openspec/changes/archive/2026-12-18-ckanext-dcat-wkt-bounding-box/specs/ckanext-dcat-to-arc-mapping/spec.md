## ADDED Requirements

### Requirement: Study Bounding Box MUST come from the WKT geometry

When a `dcat:Dataset`'s `dct:spatial` location has `locn:geometry` literals typed `gsp:wktLiteral`, the ckanext-dcat
mapper MUST add a Study `Spatial Sampling` table with one `Bounding Box` parameter, formatted `south west north east` by
`middleware.payload.geo.bounding_box`. The box MUST be the minimum and maximum of every coordinate pair of every
literal, read in lon/lat order (Z and M values ignored). It MUST be computed from the full geometry, independent of
`spatial_extent_max_chars`. A literal without a CRS prefix or with the CRS84 prefix MUST be used; when any literal does
not parse, has another CRS prefix, or has a latitude outside [-90, 90] or a longitude outside [-180, 180], the Study
MUST NOT get the table, the mapper MUST log a WARNING naming the dataset, and MUST attach a dataset warning on the
yielded `HarvestedArc`; the dataset MUST still be harvested. Without a WKT literal, or when every literal is `EMPTY`,
the Study MUST NOT get the table and no warning is raised.

#### Scenario: Polygon

- **GIVEN** a location with `locn:geometry "POLYGON ((11.6 48.3, 11.7 48.3, 11.7 48.4, 11.6 48.3))"^^gsp:wktLiteral`
- **WHEN** it is mapped
- **THEN** the Study has a `Spatial Sampling` table whose `Bounding Box` is `48.3 11.6 48.4 11.7`

#### Scenario: Several geometries

- **GIVEN** a location with a `MULTIPOLYGON` literal and a second `POINT` literal outside it
- **WHEN** it is mapped
- **THEN** the `Bounding Box` covers all coordinates of both literals

#### Scenario: Point

- **GIVEN** a location with `locn:geometry "POINT (11.69 48.40)"^^gsp:wktLiteral`
- **WHEN** it is mapped
- **THEN** the `Bounding Box` is `48.4 11.69 48.4 11.69`

#### Scenario: Geometry over the cap

- **GIVEN** a WKT literal longer than `spatial_extent_max_chars`
- **WHEN** it is mapped
- **THEN** `Spatial Extent` is the placeholder
- **AND** the Study `Bounding Box` is computed from the full geometry

#### Scenario: No WKT or empty geometry

- **GIVEN** a location with no WKT literal, or only `POLYGON EMPTY`
- **WHEN** it is mapped
- **THEN** the Study has no `Spatial Sampling` table and the `HarvestedArc` carries no bounding-box warning

#### Scenario: Unusable WKT

- **GIVEN** a WKT literal that does not parse, has the prefix `<http://www.opengis.net/def/crs/EPSG/0/4326>`, or has a
  latitude of 120
- **WHEN** it is mapped
- **THEN** the Study has no `Spatial Sampling` table, a WARNING names the dataset, the `HarvestedArc` carries a dataset
  warning, and the ARC is still yielded

#### Scenario: CRS84 prefix

- **GIVEN** a literal `"<http://www.opengis.net/def/crs/OGC/1.3/CRS84> POINT (11.69 48.40)"^^gsp:wktLiteral`
- **WHEN** it is mapped
- **THEN** the `Bounding Box` is `48.4 11.69 48.4 11.69`
