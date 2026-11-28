from __future__ import annotations

from abc import ABCMeta, abstractmethod

from .repr import repr_with_args
from .types import SerialNumber, Spec, to_int

DEFAULT_MOD_37_36_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DEFAULT_S10_WEIGHTS = [8, 6, 4, 2, 3, 5, 9, 7]


class ChecksumValidator(metaclass=ABCMeta):
    def __repr__(self) -> str:
        return repr_with_args(self)

    @abstractmethod
    def _check_digit(self, serial_number: SerialNumber) -> int | str:
        """Calculate the check digit for the given serial number. Most
        algorithms return a numeric check digit, but some may return a
        string representation (most notably Mod_37_36 and Mod11).
        """
        raise NotImplementedError

    def compute_check_digit(self, serial_number: SerialNumber) -> str:
        """Compute the expected check digit string for the given serial number."""
        return str(self._check_digit(serial_number))

    def passes(self, serial_number: SerialNumber, check_digit: str) -> bool:
        """Check if the serial number passes the checksum validation."""
        try:
            expected = self._check_digit(serial_number)
            if isinstance(expected, str):
                return expected == check_digit.upper()
            return expected == int(check_digit)
        except (ValueError, TypeError):
            return False

    @classmethod
    def from_spec(cls, validation_spec: Spec) -> ChecksumValidator | None:
        checksum_spec = validation_spec.get("checksum")
        if not checksum_spec:
            return None

        strategy = checksum_spec.get("name")
        if strategy == "s10":
            return S10(
                weights=checksum_spec.get("weightings"),
                modulo=checksum_spec.get("modulo", 11),
            )

        if strategy == "mod7":
            return Mod7(modulo=checksum_spec.get("modulo", 7))

        if strategy == "mod10":
            return Mod10(
                odds_multiplier=checksum_spec.get("odds_multiplier"),
                evens_multiplier=checksum_spec.get("evens_multiplier"),
                reverse=checksum_spec.get("reverse", False),
                modulo=checksum_spec.get("modulo", 10),
            )

        if strategy == "mod11":
            return Mod11(
                weights=checksum_spec.get("weightings"),
                modulo=checksum_spec.get("modulo", 11),
                reverse=checksum_spec.get("reverse", False),
                check_digit_10=checksum_spec.get("check_digit_10", "X"),
                check_digit_11=checksum_spec.get("check_digit_11", "0"),
            )

        if strategy == "mod_37_36":
            return Mod_37_36(
                modulo=checksum_spec.get("modulo", 36),
                alphabet=checksum_spec.get("alphabet", DEFAULT_MOD_37_36_ALPHABET),
            )

        if strategy == "sum_product_with_weightings_and_modulo":
            return SumProductWithWeightsAndModulo(
                weights=checksum_spec["weightings"],
                first_modulo=checksum_spec["modulo1"],
                second_modulo=checksum_spec["modulo2"],
            )

        if strategy == "luhn":
            return Luhn(modulo=checksum_spec.get("modulo", 10))

        if strategy == "damm":
            return Damm()

        if strategy == "verhoeff":
            return Verhoeff()

        raise ValueError(f"Unknown checksum: {strategy}")


class S10(ChecksumValidator):
    WEIGHTS = DEFAULT_S10_WEIGHTS

    def __init__(self, weights: list[int] | None = None, modulo: int = 11):
        self.weights = list(weights) if weights is not None else list(self.WEIGHTS)
        self.modulo = modulo

    def __repr__(self) -> str:
        if self.weights == self.WEIGHTS and self.modulo == 11:
            return repr_with_args(self)
        return repr_with_args(self, weights=self.weights, modulo=self.modulo)

    def _check_digit(self, serial_number: SerialNumber) -> int:
        total = 0
        for digit, weight in zip(serial_number, self.weights):
            total += int(digit) * weight

        remainder = total % self.modulo
        if remainder == 1:
            return 0

        if remainder == 0:
            return 5

        return self.modulo - remainder


class Mod10(ChecksumValidator):
    def __init__(
        self,
        odds_multiplier: int | None = None,
        evens_multiplier: int | None = None,
        reverse: bool = False,
        modulo: int = 10,
    ):
        self.odds_multiplier = odds_multiplier
        self.evens_multiplier = evens_multiplier
        self.reverse = reverse
        self.modulo = modulo

    def __repr__(self) -> str:
        kwargs: dict[str, object] = {
            "odds_multiplier": self.odds_multiplier,
            "evens_multiplier": self.evens_multiplier,
            "reverse": self.reverse,
        }
        if self.modulo != 10:
            kwargs["modulo"] = self.modulo
        return repr_with_args(self, **kwargs)

    def _check_digit(self, serial_number: SerialNumber) -> int:
        total = 0
        digits = reversed(serial_number) if self.reverse else serial_number
        for index, digit in enumerate(digits):
            val = int(digit)
            is_even_index = index % 2 == 0
            is_odd_index = not is_even_index

            if is_odd_index and self.odds_multiplier:
                total += val * self.odds_multiplier
            elif is_even_index and self.evens_multiplier:
                total += val * self.evens_multiplier
            else:
                total += val

        check = total % self.modulo
        if check != 0:
            check = self.modulo - check

        return check


class Mod7(ChecksumValidator):
    def __init__(self, modulo: int = 7):
        self.modulo = modulo

    def __repr__(self) -> str:
        if self.modulo == 7:
            return repr_with_args(self)
        return repr_with_args(self, modulo=self.modulo)

    def _check_digit(self, serial_number: SerialNumber) -> int:
        return to_int(serial_number) % self.modulo


class Mod11(ChecksumValidator):
    """Weighted Modulo 11 check digit validator (used by ISBN-10, ISO 7064, and shipping barcodes)."""

    def __init__(
        self,
        weights: list[int] | None = None,
        modulo: int = 11,
        reverse: bool = False,
        check_digit_10: str = "X",
        check_digit_11: str = "0",
    ):
        self.weights = list(weights) if weights is not None else None
        self.modulo = modulo
        self.reverse = reverse
        self.check_digit_10 = check_digit_10
        self.check_digit_11 = check_digit_11

    def __repr__(self) -> str:
        return repr_with_args(
            self,
            weights=self.weights,
            modulo=self.modulo,
            reverse=self.reverse,
            check_digit_10=self.check_digit_10,
            check_digit_11=self.check_digit_11,
        )

    def _check_digit(self, serial_number: SerialNumber) -> str:
        digits = list(reversed(serial_number)) if self.reverse else list(serial_number)
        if self.weights is not None:
            weights = self.weights
        else:
            # Standard repeating weights 2..7 from right to left when not explicitly supplied.
            weights = [((i % 6) + 2) for i in range(len(digits))]
            if not self.reverse:
                weights = list(reversed(weights))

        total = sum(int(digit) * weight for digit, weight in zip(digits, weights))
        check = self.modulo - (total % self.modulo)
        if check == self.modulo:
            return self.check_digit_11
        if check == 10:
            return self.check_digit_10
        return str(check)


class Mod_37_36(ChecksumValidator):
    MOD = 36

    def __init__(self, modulo: int = 36, alphabet: str = DEFAULT_MOD_37_36_ALPHABET):
        self.modulo = modulo
        self.alphabet = alphabet

    def __repr__(self) -> str:
        if self.modulo == self.MOD and self.alphabet == DEFAULT_MOD_37_36_ALPHABET:
            return repr_with_args(self)
        return repr_with_args(self, modulo=self.modulo, alphabet=self.alphabet)

    def _check_digit(self, serial_number: SerialNumber) -> str:
        # From https://esolutions.dpd.com/dokumente/DPD_Parcel_Label_Specification_2.4.1_EN.pdf
        mod = self.modulo
        cd = mod
        for char in serial_number:
            val = self.alphabet.find(char.upper())
            if val < 0:
                raise ValueError(f"Character '{char}' not in alphabet")
            cd = val + cd
            if cd > mod:
                cd = cd - mod
            cd = cd * 2
            if cd > mod:
                cd = cd - (mod + 1)
        cd = (mod + 1) - cd
        if cd == mod:
            cd = 0

        if cd < 0 or cd >= mod:
            raise ValueError(
                f"Invalid calculated check digit: {cd} expected range [0-{mod - 1}]",
            )

        return self.alphabet[cd]

    def passes(self, serial_number: SerialNumber, check_digit: str) -> bool:
        try:
            return self._check_digit(serial_number) == check_digit.upper()
        except (ValueError, TypeError):
            return False


class SumProductWithWeightsAndModulo(ChecksumValidator):
    def __init__(self, weights: list[int], first_modulo: int, second_modulo: int):
        self.weights = weights
        self.first_modulo = first_modulo
        self.second_modulo = second_modulo

    def __repr__(self) -> str:
        return repr_with_args(
            self,
            weights=self.weights,
            first_modulo=self.first_modulo,
            second_modulo=self.second_modulo,
        )

    def _check_digit(self, serial_number: SerialNumber) -> int:
        total = 0
        for digit, weight in zip(serial_number, self.weights):
            total += int(digit) * weight
        return total % self.first_modulo % self.second_modulo


class Luhn(ChecksumValidator):
    """Luhn algorithm for validating a checksum digit.

    See https://en.wikipedia.org/wiki/Luhn_algorithm
    """

    def __init__(self, modulo: int = 10):
        self.modulo = modulo

    def __repr__(self) -> str:
        if self.modulo == 10:
            return repr_with_args(self)
        return repr_with_args(self, modulo=self.modulo)

    def _check_digit(self, serial_number: SerialNumber) -> int:
        total = 0
        digits = list(serial_number)[::-1]
        for i, c in enumerate(digits):
            x = int(c)
            if i % 2 == 0:
                x *= 2
            if x > 9:
                x -= 9
            total += x
        check = total % self.modulo
        if check != 0:
            check = self.modulo - check
        return check


class Damm(ChecksumValidator):
    """Damm quasigroup check digit algorithm.

    Detects all single-digit errors and all adjacent transposition errors.
    See https://en.wikipedia.org/wiki/Damm_algorithm
    """

    _MATRIX = (
        (0, 3, 1, 7, 5, 9, 8, 6, 4, 2),
        (7, 0, 9, 2, 1, 5, 4, 8, 6, 3),
        (4, 2, 0, 6, 8, 7, 1, 3, 5, 9),
        (1, 7, 5, 0, 9, 8, 3, 4, 2, 6),
        (6, 1, 2, 3, 0, 4, 5, 9, 7, 8),
        (3, 6, 7, 4, 2, 0, 9, 5, 8, 1),
        (5, 8, 6, 9, 7, 2, 0, 1, 3, 4),
        (8, 9, 4, 5, 3, 6, 2, 0, 1, 7),
        (9, 4, 3, 8, 6, 1, 7, 2, 0, 5),
        (2, 5, 8, 1, 4, 3, 6, 7, 9, 0),
    )

    def _check_digit(self, serial_number: SerialNumber) -> int:
        interim = 0
        for digit in serial_number:
            interim = self._MATRIX[interim][int(digit)]
        return interim


class Verhoeff(ChecksumValidator):
    """Verhoeff dihedral group D5 check digit algorithm.

    Detects all single-digit errors and all adjacent transposition errors.
    See https://en.wikipedia.org/wiki/Verhoeff_algorithm
    """

    _D = (
        (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
        (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
        (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
        (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
        (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
        (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
        (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
        (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
        (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
        (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
    )
    _P = (
        (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
        (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
        (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
        (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
        (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
        (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
        (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
        (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
    )
    _INV = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)

    def _check_digit(self, serial_number: SerialNumber) -> int:
        c = 0
        for i, digit in enumerate(reversed(serial_number), start=1):
            c = self._D[c][self._P[i % 8][int(digit)]]
        return self._INV[c]
