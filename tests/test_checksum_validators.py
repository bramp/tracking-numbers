import pytest

from tracking_numbers_core.checksum_validator import (
    S10,
    ChecksumValidator,
    Damm,
    Luhn,
    Mod7,
    Mod10,
    Mod11,
    Mod_37_36,
    SumProductWithWeightsAndModulo,
    Verhoeff,
)
from tracking_numbers_core.serial_number import DefaultSerialNumberParser

serials_and_checks = [
    (
        "12345678",
        {
            "S10": "5",
            "Mod10": "4",
            "Mod7": "2",
            "Mod_37_36": "W",
            "Luhn": "2",
            "SumProduct": "4",
        },
    ),
    (
        "45678",
        {
            "S10": 8,
            "Mod10": "0",
            "Mod7": "3",
            "Mod_37_36": "V",
            "Luhn": "0",
            "SumProduct": "2",
        },
    ),
    (
        "00007",
        {
            "S10": 1,
            "Mod10": "3",
            "Mod7": "0",
            "Mod_37_36": "I",
            "Luhn": "5",
            "SumProduct": "0",
        },
    ),
    (
        "A12345",
        {
            "Mod_37_36": "J",
        },
    ),
]

algorithms = {
    "S10": S10(),
    "Mod10": Mod10(),
    "Mod7": Mod7(),
    "Mod_37_36": Mod_37_36(),
    "Luhn": Luhn(),
    "SumProduct": SumProductWithWeightsAndModulo([1, 2, 3], 10, 5),
}

parser = DefaultSerialNumberParser()


@pytest.mark.parametrize("serial, checks", serials_and_checks)
@pytest.mark.parametrize("algo_name", algorithms.keys())
def test_valid_checksum(algo_name, serial: str, checks: dict[str, str]):
    validator = algorithms[algo_name]
    parsed_serial = parser.parse(serial)

    if algo_name not in checks:
        try:
            validator._check_digit(parsed_serial)

            assert False, (
                f"Expected {algo_name} to fail for {serial} "
                f"instead it provided check_digit '{validator._check_digit(parsed_serial)}'"
            )

        except ValueError:
            pass

    else:
        check_digit = checks[algo_name]
        assert validator.passes(
            parsed_serial,
            check_digit,
        ), (
            f"Expected {algo_name} to pass for {serial} with check_digit {check_digit} "
            f"instead it provided check_digit '{validator._check_digit(parsed_serial)}'"
        )


def test_valid_Mod_37_36_checksum():
    # A few extra test cases for Mod_37_36 from
    # https://esolutions.dpd.com/dokumente/DPD_Parcel_Label_Specification_2.4.1_EN.pdf
    test_cases = [
        ("123AB", "X"),
        ("ABC987", "E"),
    ]

    validator = algorithms["Mod_37_36"]
    for serial, expected in test_cases:
        parsed_serial = parser.parse(serial)
        assert validator.passes(
            parsed_serial,
            expected,
        ), (
            f"Expected Mod_37_36 to pass for {serial} with check_digit {expected} "
            f"instead it provided check_digit '{validator._check_digit(parsed_serial)}'"
        )


def test_valid_Luhn_checksum():
    # A few extra test cases for Luhn from
    # https://en.wikipedia.org/wiki/Luhn_algorithm
    test_cases = [
        ("1789372997", "4"),
    ]

    validator = algorithms["Luhn"]
    for serial, expected in test_cases:
        parsed_serial = parser.parse(serial)
        assert validator.passes(
            parsed_serial,
            expected,
        ), (
            f"Expected Luhn to pass for {serial} with check_digit {expected} "
            f"instead it provided check_digit '{validator._check_digit(parsed_serial)}'"
        )


def test_mod10_reverse():
    # USPS IMpb N uses mod10 with evens_multiplier=3, odds_multiplier=1, reverse=True.
    # For an even-length serial number, reverse=True swaps which digits get multiplied by 3.
    validator = Mod10(odds_multiplier=1, evens_multiplier=3, reverse=True)
    forward_validator = Mod10(odds_multiplier=1, evens_multiplier=3, reverse=False)

    # Using a 2-digit serial "12":
    #   forward: 1*3 + 2*1 = 5 -> check digit 5
    #   reverse: 2*3 + 1*1 = 7 -> check digit 3
    parsed_serial = parser.parse("12")
    assert validator.passes(parsed_serial, "3")
    assert not validator.passes(parsed_serial, "5")
    assert forward_validator.passes(parsed_serial, "5")


def test_mod11_checksum():
    # ISBN-10 style weights [10, 9, ..., 2]: 0-306-40615-2 and 0-8044-2957-X
    isbn_validator = Mod11(weights=[10, 9, 8, 7, 6, 5, 4, 3, 2])
    assert isbn_validator.passes(parser.parse("030640615"), "2")
    assert isbn_validator.passes(parser.parse("080442957"), "X")
    assert isbn_validator.passes(parser.parse("080442957"), "x")
    assert not isbn_validator.passes(parser.parse("030640615"), "3")

    # Default repeating weights 2..7 right-to-left: "036532" -> 0*7+3*6+6*5+5*4+3*3+2*2 = 81; 11-(81%11) = 7
    default_validator = Mod11()
    assert default_validator.passes(parser.parse("036532"), "7")
    assert not default_validator.passes(parser.parse("036532"), "8")


def test_damm_checksum():
    # Standard Wikipedia example: 572 -> check digit 4
    validator = Damm()
    assert validator.passes(parser.parse("572"), "4")
    assert not validator.passes(parser.parse("572"), "5")
    # Adjacent transposition 527 must not keep check digit 4
    assert not validator.passes(parser.parse("527"), "4")


def test_verhoeff_checksum():
    # Standard Wikipedia example: 236 -> check digit 3
    validator = Verhoeff()
    assert validator.passes(parser.parse("236"), "3")
    assert not validator.passes(parser.parse("236"), "4")
    # Adjacent transposition 263 must not keep check digit 3
    assert not validator.passes(parser.parse("263"), "3")


@pytest.mark.parametrize(
    "checksum_spec, expected_cls",
    [
        ({"name": "s10", "modulo": 11, "weightings": [8, 6, 4, 2, 3, 5, 9, 7]}, S10),
        ({"name": "mod7", "modulo": 7}, Mod7),
        ({"name": "mod10", "modulo": 10, "evens_multiplier": 3, "odds_multiplier": 1, "reverse": True}, Mod10),
        ({"name": "mod11", "modulo": 11, "weightings": [10, 9, 8, 7, 6, 5, 4, 3, 2]}, Mod11),
        ({"name": "mod_37_36", "modulo": 36, "alphabet": "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"}, Mod_37_36),
        ({"name": "luhn", "modulo": 10}, Luhn),
        ({"name": "damm"}, Damm),
        ({"name": "verhoeff"}, Verhoeff),
    ],
)
def test_from_spec_all_checksums(checksum_spec, expected_cls):
    validator = ChecksumValidator.from_spec({"checksum": checksum_spec})
    assert isinstance(validator, expected_cls)
