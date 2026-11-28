from __future__ import annotations

import random
import string
from dataclasses import dataclass
from re import Match, Pattern

from .checksum_validator import ChecksumValidator
from .compat import build_search_regex, parse_regex
from .repr import repr_with_args
from .serial_number import DefaultSerialNumberParser, SerialNumberParser, UPSSerialNumberParser
from .types import Confidence, Courier, Info, Product, SerialNumber, Spec, TrackingNumber, ValidationError
from .value_matcher import ValueMatcher

MatchData = dict[str, str]


@dataclass
class Additional:
    """Spec for extracting additional information from the tracking number."""

    name: str
    regex_group_name: str
    value_matchers: list[tuple[ValueMatcher, Info]]

    @classmethod
    def from_spec(cls, spec: Spec) -> Additional:
        value_matchers: list[tuple[ValueMatcher, Info]] = []
        for value_matcher_spec in spec["lookup"]:
            # Create a copy of the value_matcher_spec without the 'matches' and 'matches_regex' keys,
            # preserving JSON key order so codegen output is deterministic across PYTHONHASHSEED values.
            info = {k: v for k, v in value_matcher_spec.items() if k not in ("matches", "matches_regex")}

            value_matchers.append((ValueMatcher.from_spec(value_matcher_spec), info))

        return Additional(
            name=spec["name"],
            regex_group_name=spec["regex_group_name"],
            value_matchers=value_matchers,
        )


@dataclass
class AdditionalValidator:
    """Spec for validating additional information extracted from the tracking number."""

    exists: list[str]

    @classmethod
    def from_spec(cls, spec: Spec | None) -> AdditionalValidator | None:
        if spec is None or "exists" not in spec:
            return None

        return AdditionalValidator(
            exists=[key for key in spec["exists"]],
        )


class TrackingNumberDefinition:
    """Represents a tracking number definition.

    Attributes:
        courier: The courier associated with this tracking number definition.
        product: The product or service type for the tracking number definition.
        number_regex: Regex pattern to match and parse the tracking number.
        tracking_url_template: Template for generating tracking URLs.
        serial_number_parser: Parser for extracting serial number from the tracking number.
        additional: List of additional information extractors.
        additional_validator: Validator for additional extracted information.
        checksum_validator: Validator for the tracking number's checksum digit.
        example_numbers: Valid example tracking numbers from the courier specification.

    """

    courier: Courier
    product: Product
    number_regex: Pattern[str]
    tracking_url_template: str | None
    serial_number_parser: SerialNumberParser
    additional: list[Additional]
    additional_validator: AdditionalValidator | None
    checksum_validator: ChecksumValidator | None
    example_numbers: tuple[str, ...]
    _search_regex: Pattern[str] | None

    def __init__(
        self,
        courier: Courier,
        product: Product,
        number_regex: Pattern[str],
        tracking_url_template: str | None,
        serial_number_parser: SerialNumberParser,
        additional: list[Additional],
        additional_validator: AdditionalValidator | None,
        checksum_validator: ChecksumValidator | None,
        example_numbers: tuple[str, ...] = (),
    ):
        self.courier = courier
        self.product = product
        self.number_regex = number_regex
        self.tracking_url_template = tracking_url_template
        self.serial_number_parser = serial_number_parser
        self.additional = additional
        self.additional_validator = additional_validator
        self.checksum_validator = checksum_validator
        self.example_numbers = tuple(example_numbers)
        self._search_regex = None

    def __repr__(self) -> str:
        return repr_with_args(
            self,
            courier=self.courier,
            product=self.product,
            number_regex=self.number_regex,
            tracking_url_template=self.tracking_url_template,
            serial_number_parser=self.serial_number_parser,
            additional=self.additional,
            additional_validator=self.additional_validator,
            checksum_validator=self.checksum_validator,
            example_numbers=self.example_numbers,
        )

    @property
    def search_regex(self) -> Pattern[str]:
        """Lazily compiled boundary-anchored regex for scanning blocks of text."""
        if self._search_regex is None:
            self._search_regex = build_search_regex(self.number_regex)
        return self._search_regex

    @classmethod
    def from_spec(cls, courier: Courier, tn_spec: Spec) -> TrackingNumberDefinition:
        product = Product(
            name=tn_spec["name"],
            id=tn_spec.get("id"),
            description=tn_spec.get("description"),
        )
        tracking_url_template = tn_spec.get("tracking_url")
        number_regex = parse_regex(tn_spec["regex"])

        # Optional additional validation, that provides mappings to countries, mail classes, etc.
        additional_spec = tn_spec.get("additional")
        additional: list[Additional] = []
        if isinstance(additional_spec, list):
            for spec in additional_spec:
                additional.append(Additional.from_spec(spec))

        validation_spec = tn_spec["validation"]
        serial_number_parser = (
            UPSSerialNumberParser() if courier.code == "ups" else DefaultSerialNumberParser.from_spec(validation_spec)
        )

        # Additional validation that is required
        additional_validation_spec = validation_spec.get("additional")
        additional_validator = AdditionalValidator.from_spec(additional_validation_spec)

        # Valid example tracking numbers from the courier spec (whitespace-stripped & deduplicated)
        raw_valid = (tn_spec.get("test_numbers") or {}).get("valid", [])
        example_numbers: list[str] = []
        seen_examples: set[str] = set()
        for raw_num in raw_valid:
            compact = _remove_whitespace(str(raw_num))
            if compact and compact not in seen_examples:
                seen_examples.add(compact)
                example_numbers.append(compact)

        return TrackingNumberDefinition(
            courier=courier,
            product=product,
            number_regex=number_regex,
            tracking_url_template=tracking_url_template,
            serial_number_parser=serial_number_parser,
            additional=additional,
            additional_validator=additional_validator,
            checksum_validator=ChecksumValidator.from_spec(validation_spec),
            example_numbers=tuple(example_numbers),
        )

    def _compute_confidence(
        self,
        match: Match[str],
        validation_errors: list[ValidationError],
        *,
        was_lowercased: bool,
    ) -> Confidence:
        if validation_errors:
            return Confidence.INVALID

        if self.checksum_validator is not None:
            confidence = Confidence.HIGH
        elif self._has_distinctive_prefix(match):
            confidence = Confidence.MEDIUM
        else:
            confidence = Confidence.LOW

        if was_lowercased:
            confidence = confidence.downgrade()

        return confidence

    @staticmethod
    def _has_distinctive_prefix(match: Match[str]) -> bool:
        """Returns True when the regex matched at least 2 non-whitespace carrier prefix chars before SerialNumber."""
        if "SerialNumber" not in match.re.groupindex:
            return False
        serial_start = match.start("SerialNumber")
        if serial_start < 0:
            return False
        prefix = _remove_whitespace(match.string[match.start() : serial_start])
        return len(prefix) >= 2

    def _build_tracking_number(
        self,
        tracking_number: str,
        match: Match[str],
        *,
        was_lowercased: bool = False,
    ) -> TrackingNumber:
        match_data = match.groupdict()
        serial_number = self._get_serial_number(match_data)
        tracking_url = self.tracking_url(tracking_number)

        additional: dict[str, Info] = {}
        for addition in self.additional:
            info = self._get_additional(addition, match_data)
            if info:
                additional[addition.name] = info

        validation_errors = self._get_validation_errors(
            serial_number,
            additional,
            match_data,
        )
        has_checksum = self.checksum_validator is not None
        confidence = self._compute_confidence(
            match,
            validation_errors,
            was_lowercased=was_lowercased,
        )

        return TrackingNumber(
            number=tracking_number,
            courier=self.courier,
            product=self.product,
            match_data=match_data,
            serial_number=serial_number,
            tracking_url=tracking_url,
            additional=additional,
            validation_errors=validation_errors,
            has_checksum=has_checksum,
            confidence=confidence,
        )

    def test(self, tracking_number: str) -> TrackingNumber | None:
        was_lowercased = any(ch.islower() for ch in tracking_number)
        normalized = tracking_number.upper()
        match = self.number_regex.fullmatch(normalized)
        if not match:
            return None

        return self._build_tracking_number(normalized, match, was_lowercased=was_lowercased)

    def search(self, text: str) -> list[TrackingNumber]:
        """Scans a block of text for all substrings matching this definition."""
        results: list[TrackingNumber] = []
        for match in self.search_regex.finditer(text):
            raw = match.group(0).strip()
            # Re-verify via test() on the matched substring so match_data,
            # lowercase confidence downgrade, and validation behave identically to test().
            parsed = self.test(raw)
            if parsed is not None:
                results.append(parsed)
        return results

    def _mutable_serial_positions(self, base: str, match: Match[str]) -> list[int]:
        """Returns indices inside `SerialNumber` that can be freely randomized without breaking format rules."""
        if "SerialNumber" not in match.re.groupindex:
            return []

        serial_start, serial_end = match.span("SerialNumber")
        if serial_start < 0:
            return []

        # Preserve spans used by lookup tables (`additional`) and fixed application identifiers
        locked_groups = {addition.regex_group_name for addition in self.additional} | {"ApplicationIdentifier"}
        locked_indices: set[int] = set()
        for group_name in locked_groups:
            if group_name in match.re.groupindex:
                g_start, g_end = match.span(group_name)
                if g_start >= 0:
                    locked_indices.update(range(g_start, g_end))

        mutable: list[int] = []
        for idx in range(serial_start, serial_end):
            if idx in locked_indices:
                continue
            ch = base[idx]
            if ch.isdigit():
                probes = ("0", "9")
            elif ch.isalpha():
                probes = ("A", "Z")
            else:
                continue

            if all(
                (probe_match := self.number_regex.fullmatch(base[:idx] + probe + base[idx + 1 :])) is not None
                and probe_match.span("SerialNumber") == (serial_start, serial_end)
                for probe in probes
            ):
                mutable.append(idx)

        return mutable

    def generate(
        self,
        *,
        rng: random.Random | None = None,
        template: str | None = None,
    ) -> str:
        """Generates a valid synthetic tracking number matching this definition.

        Uses ``template`` (if supplied) or a valid entry from ``example_numbers`` as the
        structural blueprint, randomizes unconstrained characters within ``SerialNumber``
        using ``rng``, recomputes ``CheckDigit`` when a checksum validator is present, and
        validates the result with :meth:`test`.

        Args:
            rng: Optional :class:`random.Random` instance for deterministic generation.
            template: Optional valid tracking number matching this definition to use as
                the structural template (preserving its length and fixed fields).

        Returns:
            A valid tracking number string for this definition.

        Raises:
            ValueError: If ``template`` does not match this definition or no
                ``example_numbers`` are available.
            RuntimeError: If a valid tracking number could not be synthesized.
        """
        generator = rng if rng is not None else random.Random()

        if template is not None:
            base = _remove_whitespace(template).upper()
            match = self.number_regex.fullmatch(base)
            if match is None:
                raise ValueError(f"Template {template!r} does not match definition {self.product.name!r}")
        else:
            if not self.example_numbers:
                raise ValueError(f"No example_numbers available for definition {self.product.name!r}")
            base = _remove_whitespace(generator.choice(self.example_numbers)).upper()
            match = self.number_regex.fullmatch(base)
            if match is None:
                raise RuntimeError(f"Example number {base!r} does not match definition {self.product.name!r}")

        mutable_positions = self._mutable_serial_positions(base, match)
        serial_start, serial_end = match.span("SerialNumber")
        has_check_digit = self.checksum_validator is not None and "CheckDigit" in match.re.groupindex
        check_start, check_end = match.span("CheckDigit") if has_check_digit else (-1, -1)

        for _ in range(64):
            chars = list(base)
            for idx in mutable_positions:
                if base[idx].isdigit():
                    chars[idx] = generator.choice(string.digits)
                else:
                    chars[idx] = generator.choice(string.ascii_uppercase)

            if self.checksum_validator is not None and has_check_digit and check_start >= 0:
                serial_raw = _remove_whitespace("".join(chars[serial_start:serial_end]))
                parsed_serial = self.serial_number_parser.parse(serial_raw)
                try:
                    check_digit = self.checksum_validator.compute_check_digit(parsed_serial)
                except (ValueError, TypeError):
                    continue
                if len(check_digit) != (check_end - check_start):
                    continue
                chars[check_start:check_end] = list(check_digit)

            candidate = "".join(chars)
            if mutable_positions and candidate == base:
                continue

            parsed = self.test(candidate)
            if parsed is not None and parsed.valid:
                return candidate

        raise RuntimeError(f"Failed to generate a valid tracking number for {self.product.name!r}")

    def _get_serial_number(self, match_data: MatchData) -> SerialNumber | None:
        raw_serial_number = match_data.get("SerialNumber")
        if raw_serial_number:
            return self.serial_number_parser.parse(
                _remove_whitespace(raw_serial_number),
            )

        return None

    def _get_validation_errors(
        self,
        serial_number: SerialNumber | None,
        additional: dict[str, Info],
        match_data: MatchData,
    ) -> list[ValidationError]:
        errors: list[ValidationError] = []
        checksum_error = self._get_checksum_errors(serial_number, match_data)
        if checksum_error:
            errors.append(checksum_error)

        errors += self._get_additional_error(additional)

        return errors

    def _get_checksum_errors(
        self,
        serial_number: SerialNumber | None,
        match_data: MatchData,
    ) -> ValidationError | None:
        if not self.checksum_validator:
            return None

        if not serial_number:
            return "checksum", "SerialNumber not found"

        check_digit = match_data.get("CheckDigit")
        if not check_digit:
            return "checksum", "CheckDigit not found"

        passes_checksum = self.checksum_validator.passes(
            serial_number=serial_number,
            check_digit=_remove_whitespace(check_digit),
        )

        if not passes_checksum:
            return "checksum", "Checksum validation failed"

        return None

    def _get_additional(
        self,
        additional: Additional,
        match_data: MatchData,
    ) -> Info | None:
        group_key = additional.regex_group_name
        raw_value = match_data.get(group_key)
        if not raw_value:
            # The group_key is not present in the match data
            return None

        value = _remove_whitespace(raw_value)
        for value_matcher, info in additional.value_matchers:
            if value_matcher.matches(value):
                return info

        # The group_key is present, but the value is not valid
        return None

    def _get_additional_error(
        self,
        additional: dict[str, Info],
    ) -> list[ValidationError]:
        if not self.additional_validator:
            return []

        return [
            (key, f"{key} not found in additional information")
            for key in self.additional_validator.exists
            if key not in additional
        ]

    def tracking_url(self, tracking_number: str) -> str | None:
        if not self.tracking_url_template:
            return None

        return self.tracking_url_template % tracking_number


def _remove_whitespace(value: str) -> str:
    return "".join(ch for ch in value if ch.strip())
