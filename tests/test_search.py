from __future__ import annotations

import json

import pytest

import tracking_cli
from tracking_numbers import (
    TRACKING_NUMBER_DATA_COMMIT,
    TRACKING_NUMBER_DATA_VERSION,
    Confidence,
    get_definition,
    get_tracking_number,
    possible_tracking_number,
    search_tracking_numbers,
)


def test_data_version_metadata():
    assert TRACKING_NUMBER_DATA_VERSION != "unknown"
    assert TRACKING_NUMBER_DATA_VERSION.count(".") >= 2
    assert TRACKING_NUMBER_DATA_COMMIT != "unknown"


def test_get_definition_by_name_and_id():
    by_name = get_definition("USPS IMpb N")
    by_id = get_definition("usps_impb_n")
    assert by_name is not None
    assert by_id is by_name
    assert by_name.product.id == "usps_impb_n"


def test_search_modes():
    # Block of text containing:
    # 1. Valid checksummed UPS number (lowercase to verify case-insensitivity)
    # 2. Invalid checksummed UPS number (last digit flipped)
    # 3. Valid no-checksum Amazon Logistics number
    # 4. Valid spaced USPS IMpb N number
    text = (
        "Order 1 shipped via UPS: 1z999aa10123456784.\n"
        "Typo UPS: 1Z999AA10123456785.\n"
        "Amazon delivery: TBA123456789012.\n"
        "USPS parcel: 9400 1112 0108 0805 4830 16.\n"
    )

    strict = search_tracking_numbers(text, mode="strict")
    strict_numbers = {"".join(m.number.split()) for m in strict}
    assert "1Z999AA10123456784" in strict_numbers
    assert "9400111201080805483016" in strict_numbers
    assert "TBA123456789012" not in strict_numbers
    assert "1Z999AA10123456785" not in strict_numbers
    assert all(m.valid for m in strict)

    valid = search_tracking_numbers(text, mode="valid")
    valid_numbers = {"".join(m.number.split()) for m in valid}
    assert "1Z999AA10123456784" in valid_numbers
    assert "TBA123456789012" in valid_numbers
    assert "9400111201080805483016" in valid_numbers
    assert "1Z999AA10123456785" not in valid_numbers
    assert all(m.valid for m in valid)

    all_matches = search_tracking_numbers(text, mode="all")
    all_numbers = {"".join(m.number.split()) for m in all_matches}
    assert "1Z999AA10123456785" in all_numbers
    assert any(not m.valid and m.number == "1Z999AA10123456785" for m in all_matches)


def test_search_deduplication():
    text = "Track 1Z999AA10123456784 or 1z999aa10123456784 again."
    deduped = search_tracking_numbers(text, mode="strict", deduplicate=True)
    raw = search_tracking_numbers(text, mode="strict", deduplicate=False)
    assert len(deduped) == 1
    assert len(raw) == 2


def test_search_does_not_span_newlines():
    # Variable-length USPS IMpb N followed by digits on the next line must not greedily cross the newline.
    multiline_usps = "Your package has shipped!\nTracking number:\n9400111201080805483016\n2025 Acme Store"
    matches = search_tracking_numbers(multiline_usps, mode="strict")
    assert len(matches) == 1
    assert matches[0].courier.code == "usps"
    assert matches[0].number == "9400111201080805483016"

    # Separate numbers on consecutive lines must not be concatenated across a newline.
    assert search_tracking_numbers("986578\n788855", mode="strict") == []
    assert search_tracking_numbers("986578\r\n788855", mode="strict") == []

    # Horizontal spaces/tabs on a single line still match.
    spaced = search_tracking_numbers("USPS: 9400 1112\t0108 0805 4830 16", mode="strict")
    assert len(spaced) == 1
    assert "".join(spaced[0].number.split()) == "9400111201080805483016"


def test_search_invalid_mode_raises():
    with pytest.raises(ValueError, match="Unknown search mode"):
        search_tracking_numbers("1Z999AA10123456784", mode="bogus")  # type: ignore[arg-type]


def test_get_and_possible_tracking_number_case_and_validate():
    assert get_tracking_number("  1z999aa10123456784  ") is not None
    assert get_tracking_number("1Z999AA10123456785", validate=True) is None

    unvalidated = get_tracking_number("1Z999AA10123456785", validate=False)
    assert unvalidated is not None
    assert not unvalidated.valid

    possible = possible_tracking_number("1Z999AA10123456785")
    assert any(m.courier.code == "ups" and not m.valid for m in possible)


def test_confidence_tiers_and_lowercase_downgrade():
    # High: checksum-verified uppercase (or numeric-only) tracking number
    ups_upper = get_tracking_number("1Z999AA10123456784")
    assert ups_upper is not None
    assert ups_upper.has_checksum is True
    assert ups_upper.confidence is Confidence.HIGH

    usps_numeric = get_tracking_number("9400111201080805483016")
    assert usps_numeric is not None
    assert usps_numeric.has_checksum is True
    assert usps_numeric.confidence is Confidence.HIGH

    # Lowercase alphanumeric input steps confidence down by one tier: HIGH -> MEDIUM
    ups_lower = get_tracking_number("1z999aa10123456784")
    assert ups_lower is not None
    assert ups_lower.has_checksum is True
    assert ups_lower.confidence is Confidence.MEDIUM

    # Medium: no checksum, but distinctive carrier prefix (TBA, YT, 1LS, etc.)
    amazon_upper = get_tracking_number("TBA123456789012")
    assert amazon_upper is not None
    assert amazon_upper.has_checksum is False
    assert amazon_upper.confidence is Confidence.MEDIUM

    # Lowercase distinctive-prefix input steps down: MEDIUM -> LOW
    amazon_lower = get_tracking_number("tba123456789012")
    assert amazon_lower is not None
    assert amazon_lower.confidence is Confidence.LOW

    # Low: no checksum, generic numeric/alphanumeric format (e.g. bare 14-digit DHL E-Commerce)
    dhl_14 = get_tracking_number("10074042156323")
    assert dhl_14 is not None
    assert dhl_14.has_checksum is False
    assert dhl_14.confidence is Confidence.LOW

    # Invalid: structural match that failed validation
    ups_invalid = get_tracking_number("1Z999AA10123456785", validate=False)
    assert ups_invalid is not None
    assert ups_invalid.confidence is Confidence.INVALID


def test_possible_tracking_number_sorted_by_confidence():
    # 320595463938 matches FedEx Express (12) (invalid) before Purolator (12) (high) alphabetically;
    # confidence sorting must place Purolator (high) first.
    matches = possible_tracking_number("320595463938")
    assert len(matches) >= 2
    ranks = [m.confidence.rank for m in matches]
    assert ranks == sorted(ranks, reverse=True)
    assert matches[0].courier.code == "purolator"
    assert matches[0].confidence is Confidence.HIGH
    assert matches[0].has_checksum is True
    assert matches[-1].confidence is Confidence.INVALID


def test_search_propagates_lowercase_confidence():
    matches = search_tracking_numbers("Upper: 1Z999AA10123456784  Lower: tba123456789012", mode="valid")
    by_num = {m.number: m for m in matches}
    assert by_num["1Z999AA10123456784"].confidence is Confidence.HIGH
    assert by_num["TBA123456789012"].confidence is Confidence.LOW


def test_search_returns_exact_character_spans():
    text = "Tracking #: 9400 1112 0108 0805 4830 16 and UPS: 1z999aa10123456784."
    matches = search_tracking_numbers(text, mode="strict")
    by_compact = {"".join(m.number.split()): m for m in matches}

    usps = by_compact["9400111201080805483016"]
    assert usps.span is not None
    assert text[usps.span[0] : usps.span[1]] == "9400 1112 0108 0805 4830 16"

    ups = by_compact["1Z999AA10123456784"]
    assert ups.span is not None
    assert text[ups.span[0] : ups.span[1]] == "1z999aa10123456784"


def test_cli_scan_and_version(capsys: pytest.CaptureFixture[str]):
    rc = tracking_cli.main(["scan", "--mode", "strict", "--json", "Shipped: 1Z999AA10123456784"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 1
    assert payload[0]["courier"] == "ups"
    assert payload[0]["number"] == "1Z999AA10123456784"
    assert payload[0]["valid"] is True
    assert payload[0]["has_checksum"] is True
    assert payload[0]["confidence"] == "high"

    rc = tracking_cli.main(["version"])
    assert rc == 0
    assert TRACKING_NUMBER_DATA_VERSION in capsys.readouterr().out


def test_evri_and_dpd_14_numeric_detection():
    evri = get_tracking_number("H03TCA0000000118")
    assert evri is not None
    assert evri.valid is True
    assert evri.courier.code == "evri"
    assert evri.product.name == "Evri (16)"
    assert evri.confidence is Confidence.MEDIUM

    matches = possible_tracking_number("15504366056765")
    by_courier = {m.courier.code: m for m in matches}
    assert "dpd" in by_courier
    assert "dhl" in by_courier
    dpd = by_courier["dpd"]
    assert dpd.valid is True
    assert dpd.product.name == "DPD (14 numeric)"
    assert dpd.confidence is Confidence.LOW
