from __future__ import annotations

import random

import pytest

from tracking_numbers import generate_tracking_number, get_definition
from tracking_numbers._generated import DEFINITIONS
from tracking_numbers_core.definition import TrackingNumberDefinition


@pytest.mark.parametrize(
    "definition",
    DEFINITIONS,
    ids=[d.product.name for d in DEFINITIONS],
)
def test_generate_valid_and_diverse_for_all_definitions(definition: TrackingNumberDefinition) -> None:
    rng = random.Random(42)
    generated = [definition.generate(rng=rng) for _ in range(10)]

    for num in generated:
        parsed = definition.test(num)
        assert parsed is not None, f"Generated {num!r} did not match {definition.product.name}"
        assert parsed.valid, (
            f"Generated {num!r} failed validation for {definition.product.name}: {parsed.validation_errors}"
        )

    # All 10 draws should be distinct (huge output space, zero collisions)
    assert len(set(generated)) == 10


@pytest.mark.parametrize(
    "definition",
    DEFINITIONS,
    ids=[d.product.name for d in DEFINITIONS],
)
def test_generate_is_deterministic_with_seeded_rng(definition: TrackingNumberDefinition) -> None:
    first = definition.generate(rng=random.Random(12345))
    second = definition.generate(rng=random.Random(12345))
    assert first == second


def test_generate_with_template_preserves_length_and_additional_fields() -> None:
    usps = get_definition("USPS IMpb N")
    assert usps is not None

    template_22 = "9400111206206406260787"
    generated = usps.generate(rng=random.Random(7), template=template_22)
    assert len(generated) == len(template_22)
    assert generated != template_22
    parsed = usps.test(generated)
    assert parsed is not None and parsed.valid

    ups = get_definition("UPS")
    assert ups is not None
    ups_template = "1Z5R89390357567127"
    ups_gen = ups.generate(rng=random.Random(7), template=ups_template)
    assert len(ups_gen) == len(ups_template)
    assert ups_gen != ups_template
    ups_parsed = ups.test(ups_gen)
    assert ups_parsed is not None and ups_parsed.valid
    assert ups_parsed.match_data.get("ServiceType") == "03"


def test_generate_with_invalid_template_raises() -> None:
    ups = get_definition("UPS")
    assert ups is not None
    with pytest.raises(ValueError, match="does not match definition"):
        ups.generate(template="NOT_A_UPS_NUMBER")


def test_generate_tracking_number_top_level_api() -> None:
    num = generate_tracking_number("UPS", rng=random.Random(99))
    ups = get_definition("UPS")
    assert ups is not None
    parsed = ups.test(num)
    assert parsed is not None and parsed.valid

    with pytest.raises(ValueError, match="Unknown tracking number product"):
        generate_tracking_number("NonExistentCourier")


def test_generate_evri_and_dpd_14_numeric() -> None:
    evri_def = get_definition("Evri (16)")
    assert evri_def is not None
    evri_num = evri_def.generate(rng=random.Random(101))
    evri_parsed = evri_def.test(evri_num)
    assert evri_parsed is not None and evri_parsed.valid
    assert evri_parsed.courier.code == "evri"

    dpd_def = get_definition("DPD (14 numeric)")
    assert dpd_def is not None
    dpd_num = dpd_def.generate(rng=random.Random(102))
    assert len(dpd_num) == 14 and dpd_num.isdigit()
    dpd_parsed = dpd_def.test(dpd_num)
    assert dpd_parsed is not None and dpd_parsed.valid
    assert dpd_parsed.courier.code == "dpd"
