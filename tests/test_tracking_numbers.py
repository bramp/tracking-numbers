from __future__ import annotations

from tracking_numbers import TrackingNumberDefinition
from tracking_numbers_codegen.spec import DEFAULT_COURIER_DIR, TestCase, iter_courier_specs, iter_test_cases


def id_func(val: object) -> str | None:
    """Friendlier name in test cases to easily see which case had an issue."""
    if isinstance(val, TrackingNumberDefinition):
        return val.product.name
    return None


def _all_test_cases() -> list[TestCase]:
    test_cases: list[TestCase] = []
    for courier_spec in iter_courier_specs(DEFAULT_COURIER_DIR):
        test_cases.extend(iter_test_cases(courier_spec))
    return test_cases


def pytest_generate_tests(metafunc):
    all_cases = _all_test_cases()
    fixtures = set(metafunc.fixturenames)

    if {"definition", "number", "expected_valid"}.issubset(fixtures):
        metafunc.parametrize(
            argnames=["definition", "number", "expected_valid"],
            argvalues=all_cases,
            ids=id_func,
        )
    elif {"definition", "valid_number"}.issubset(fixtures):
        valid_cases = [(defn, num) for defn, num, expected in all_cases if expected]
        metafunc.parametrize(
            argnames=["definition", "valid_number"],
            argvalues=valid_cases,
            ids=id_func,
        )
    elif {"checksum_definition", "valid_number"}.issubset(fixtures):
        checksum_cases = [
            (defn, num) for defn, num, expected in all_cases if expected and defn.checksum_validator is not None
        ]
        metafunc.parametrize(
            argnames=["checksum_definition", "valid_number"],
            argvalues=checksum_cases,
            ids=id_func,
        )


def test_tracking_numbers(
    definition: TrackingNumberDefinition,
    number: str,
    expected_valid: bool,
):
    tracking_number = definition.test(number)
    if not tracking_number:
        assert not expected_valid, "Expected valid tracking number, but wasn't detected"
    elif not tracking_number.valid:
        assert not expected_valid, (
            f"Expected valid tracking number, but was invalid. Reasons: {tracking_number.validation_errors}"
        )
    elif tracking_number.valid:
        assert expected_valid, "Expected invalid tracking number, but was valid"


def test_check_digit_mutation_fails(
    checksum_definition: TrackingNumberDefinition,
    valid_number: str,
):
    """Mutating the CheckDigit group of any valid checksummed tracking number must fail validation."""
    match = checksum_definition.number_regex.fullmatch(valid_number)
    assert match is not None
    start, end = match.span("CheckDigit")
    original_check = valid_number[start:end].strip()

    # Pick a replacement check character different from the original.
    if original_check.isdigit():
        mutated_char = str((int(original_check) + 1) % 10)
    else:
        mutated_char = "0" if original_check != "0" else "1"

    mutated = (
        valid_number[:start] + valid_number[start:end].replace(original_check, mutated_char, 1) + valid_number[end:]
    )
    result = checksum_definition.test(mutated)
    assert result is None or not result.valid, (
        f"Expected mutated check digit {mutated!r} (from {valid_number!r}) to fail validation"
    )


def test_valid_number_found_in_text(
    definition: TrackingNumberDefinition,
    valid_number: str,
):
    """Every valid spec test number should be discoverable when embedded in prose."""
    prose = f"Your shipment tracking number is {valid_number.strip()}. Thank you!"
    matches = definition.search(prose)
    assert any(m.valid for m in matches), f"Expected {definition.product.name} to find {valid_number!r} in prose"
