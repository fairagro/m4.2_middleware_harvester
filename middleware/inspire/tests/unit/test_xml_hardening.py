"""XML hardening regression tests for the INSPIRE CSW path.

These guard `openspec/specs/csw-xml-hardening/`. lxml parser flags are not introspectable,
so every assertion here is behavioural: parse a hostile document and check what comes out.
"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import lxml.etree  # type: ignore[import-untyped]
import pytest

from middleware.inspire.getrecords_xml import prepare_xml_paging
from middleware.inspire.xml_hardening import HARDENED_XML_PARSER

_SECRET = "LEAKED-FILE-CONTENTS"

_INTERNAL_ENTITY_DOC = b'<!DOCTYPE d [<!ENTITY payload "EXPANDED">]><d>&payload;</d>'

_ISO_WITH_COMMENT = b"""<?xml version="1.0"?>
<gmd:MD_Metadata xmlns:gmd="http://www.isotc211.org/2005/gmd">
  <!-- a comment OWSLib expects to be stripped -->
  <gmd:fileIdentifier>abc-123</gmd:fileIdentifier>
</gmd:MD_Metadata>"""


@pytest.fixture
def external_entity_doc(tmp_path: Path) -> bytes:
    """Hostile document whose external entity points at a readable local file."""
    target = tmp_path / "secret.txt"
    target.write_text(_SECRET, encoding="utf-8")
    return f'<!DOCTYPE d [<!ENTITY leak SYSTEM "{target.as_uri()}">]><d>&leak;</d>'.encode()


def _parse_text(payload: bytes) -> str | None:
    """Parse with the installed default parser, returning root text or None on rejection."""
    try:
        text: str | None = lxml.etree.fromstring(payload).text
    except lxml.etree.XMLSyntaxError:
        return None
    return text


def test_inspire_installs_its_own_default_parser() -> None:
    """Hardening is owned here, not inherited from OWSLib's import-time side effect."""
    assert lxml.etree.get_default_parser() is HARDENED_XML_PARSER


def test_internal_entities_are_not_expanded() -> None:
    assert "EXPANDED" not in (_parse_text(_INTERNAL_ENTITY_DOC) or "")


def test_external_entities_do_not_leak_file_contents(external_entity_doc: bytes) -> None:
    """Either rejection or empty text is acceptable; leaking the file is not."""
    text = _parse_text(external_entity_doc) or ""

    assert _SECRET not in text
    assert text == ""


def test_hardening_applies_on_pool_workers(external_entity_doc: bytes) -> None:
    """OWSLib calls are parsed on ThreadPoolExecutor workers (see csw-threadpool)."""
    with ThreadPoolExecutor(max_workers=1) as executor:
        internal = executor.submit(_parse_text, _INTERNAL_ENTITY_DOC).result() or ""
        external = executor.submit(_parse_text, external_entity_doc).result() or ""

    assert internal == ""
    assert external == ""


def test_comment_and_namespace_handling_is_unchanged() -> None:
    """The hardened parser must not alter the tree shape OWSLib relies on."""
    root = lxml.etree.fromstring(_ISO_WITH_COMMENT)

    assert root.find("{http://www.isotc211.org/2005/gmd}fileIdentifier").text == "abc-123"
    assert [node for node in root.iter() if isinstance(node, lxml.etree._Comment)] == []


def test_xml_query_template_cannot_expand_entities() -> None:
    """The explicitly-parsed xml_query path is hardened too."""
    hostile = (
        '<!DOCTYPE csw:GetRecords [<!ENTITY payload "EXPANDED">]>'
        '<csw:GetRecords xmlns:csw="http://www.opengis.net/cat/csw/2.0.2" '
        'service="CSW" version="2.0.2">'
        '<csw:Query typeNames="csw:Record">'
        "<csw:ElementSetName>&payload;</csw:ElementSetName>"
        "</csw:Query>"
        "</csw:GetRecords>"
    )

    root, _page_size, _start, _as_bytes = prepare_xml_paging(hostile, 10)

    assert "EXPANDED" not in (lxml.etree.tostring(root, encoding="unicode"))


def test_malformed_xml_query_still_raises_value_error() -> None:
    """Hardening must not change the operator-facing error for a broken template."""
    with pytest.raises(ValueError, match="not well-formed XML"):
        prepare_xml_paging("<csw:GetRecords>", 10)
