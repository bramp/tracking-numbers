import pytest

from tracking_cli import generate_before


def test_generate_before_simple():
    assert generate_before("ABC10", 3) == ["ABC09", "ABC08", "ABC07"]


def test_generate_before_with_step():
    assert generate_before("ABC10", 2, step=2) == ["ABC08", "ABC06"]


def test_generate_before_leading_zeros():
    assert generate_before("PREFIX007", 2) == ["PREFIX006", "PREFIX005"]


def test_generate_before_no_numeric_serial():
    with pytest.raises(ValueError, match="start value must end with a numeric serial"):
        generate_before("ABC", 1)


def test_generate_before_underflow():
    with pytest.raises(ValueError, match="numeric serial underflowed below 0"):
        generate_before("TEST2", 3)


def test_generate_before_single():
    assert generate_before("XYZ1", 1) == ["XYZ0"]
