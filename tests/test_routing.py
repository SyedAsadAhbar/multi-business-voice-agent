"""Routing tests: each number must reach the right business, and unknown numbers none.

Run with: uv run pytest
"""

import json

import pytest

from business_config import load_businesses, normalize_phone
from routing import find_called_phone, resolve_business
from tools.registry import build_tools

BUSINESSES = load_businesses()


def test_both_businesses_load():
    slugs = {b.slug for b in BUSINESSES.values()}
    assert slugs == {"pest-control", "dental-clinic"}


@pytest.mark.parametrize(
    ("dialed", "expected"),
    [
        ("+15550000001", "pest-control"),
        ("+1 (555) 000-0001", "pest-control"),  # formatting doesn't matter
        ("5550000002", "dental-clinic"),  # missing +1 is added
    ],
)
def test_number_routes_to_business(dialed, expected):
    assert resolve_business(dialed, BUSINESSES).slug == expected


def test_unknown_or_missing_number_is_rejected():
    assert resolve_business("+19998887777", BUSINESSES) is None
    assert resolve_business(None, BUSINESSES) is None


def test_metadata_wins_over_env(monkeypatch):
    monkeypatch.setenv("TEST_CALLED_PHONE", "+15550000001")
    metadata = json.dumps({"called_phone": "+15550000002"})
    assert find_called_phone(metadata, None) == ("+15550000002", "job_metadata")


def test_env_is_last_fallback(monkeypatch):
    monkeypatch.setenv("TEST_CALLED_PHONE", "+15550000001")
    assert find_called_phone(None, None) == ("+15550000001", "env")


def test_normalize_phone():
    assert normalize_phone("+1 555 000 0001") == "+15550000001"


def test_every_configured_tool_exists():
    for business in BUSINESSES.values():
        build_tools(business.tools)
        for spec in business.specialists:
            build_tools(spec.tools)


def test_unknown_tool_fails_loudly():
    with pytest.raises(ValueError, match="Unknown tool"):
        build_tools(["fly_to_the_moon"])
