"""Unit tests for ParserConfig allowed_context_url."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from middleware.parsing.parser_config import HtmlJsonldParserConfig, ParserConfig
from middleware.parsing.parser_type import ParserType


def test_jsonld_without_allowed_context_url_is_rejected() -> None:
    with pytest.raises(ValidationError, match="allowed_context_url"):
        ParserConfig.model_validate({"jsonld": {}})


def test_html_jsonld_without_allowed_context_url_is_rejected() -> None:
    with pytest.raises(ValidationError, match="allowed_context_url"):
        ParserConfig.model_validate({"html_jsonld": {}})


def test_non_jsonld_parser_without_allowed_context_url_loads() -> None:
    cfg = ParserConfig.model_validate({"mods_xml": {}})
    assert cfg.type == ParserType.mods_xml
    assert cfg.allowed_context_url is None


def test_allowed_context_url_accepts_https(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level("WARNING", logger="middleware.parsing.parser_config"):
        # YAML may supply a single string; coerce via model_validate (not __init__).
        cfg = ParserConfig.model_validate({
            "html_jsonld": {"allowed_context_url": "https://schema.org/"},
        })
    assert cfg.allowed_context_url == ["https://schema.org/"]
    assert not any("allowed_context_url is unset" in r.message for r in caplog.records)


def test_allowed_context_url_accepts_list() -> None:
    cfg = ParserConfig(
        html_jsonld=HtmlJsonldParserConfig(
            allowed_context_url=["https://schema.org/", "https://bioschemas.org/"],
        ),
    )
    assert cfg.allowed_context_url == ["https://schema.org/", "https://bioschemas.org/"]


def test_allowed_context_url_rejects_non_http() -> None:
    with pytest.raises(ValidationError, match="http"):
        ParserConfig.model_validate({
            "jsonld": {"allowed_context_url": "ftp://example.org/ctx"},
        })


def test_allowed_context_url_rejects_hostless_https() -> None:
    with pytest.raises(ValidationError, match="absolute http"):
        ParserConfig.model_validate({
            "jsonld": {"allowed_context_url": "https://"},
        })


def test_parser_config_type_as_key_nested() -> None:
    cfg = ParserConfig.model_validate({
        "html_jsonld": {"allowed_context_url": "https://schema.org/"},
    })
    assert cfg.type == ParserType.html_jsonld
    assert cfg.allowed_context_url == ["https://schema.org/"]


def test_parser_config_legacy_type_is_rejected() -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ParserConfig.model_validate({
            "type": ParserType.jsonld,
            "allowed_context_url": "https://schema.org/",
        })


def test_parser_config_rejects_two_type_keys() -> None:
    with pytest.raises(ValidationError, match="exactly one"):
        ParserConfig.model_validate({"html_jsonld": {}, "jsonld": {}})


def test_parser_config_forbids_unknown_root_fields() -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ParserConfig.model_validate({
            "html_jsonld": {},
            "allowed_context_url": "https://schema.org/",
        })


def test_legacy_flat_type_with_jsonld_fields_is_rejected() -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ParserConfig.model_validate({
            "type": ParserType.phenoroam_xml,
            "allowed_context_url": "https://schema.org/",
            "jsonld_parse_threshold_bytes": 1,
        })


def test_nested_non_jsonld_ignores_jsonld_only_child_fields() -> None:
    cfg = ParserConfig.model_validate({
        "phenoroam_xml": {
            "allowed_context_url": "https://schema.org/",
            "jsonld_parse_threshold_bytes": 1,
        },
    })
    assert cfg.type == ParserType.phenoroam_xml
    assert cfg.allowed_context_url is None
    assert cfg.jsonld_parse_threshold_bytes == 65536
