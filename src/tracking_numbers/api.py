from __future__ import annotations

import random
from typing import Literal

from tracking_numbers._generated import (
    DEFINITIONS,
    TRACKING_NUMBER_DATA_COMMIT,
    TRACKING_NUMBER_DATA_VERSION,
)
from tracking_numbers_core.definition import TrackingNumberDefinition
from tracking_numbers_core.types import TrackingNumber

SearchMode = Literal["strict", "valid", "all"]


def get_tracking_number(number: str, validate: bool = True) -> TrackingNumber | None:
    """Returns the highest-confidence TrackingNumber that matches the given number.

    Args:
        number: The tracking number to match.
        validate: Whether to validate the tracking number (e.g. checksum and
            additional rules). Defaults to True.

    Returns:
        The best matching TrackingNumber, or None if no match is found.

    """
    matches = possible_tracking_number(number)
    for tracking_number in matches:
        if not validate or tracking_number.valid:
            return tracking_number

    return None


def possible_tracking_number(number: str) -> list[TrackingNumber]:
    """Returns all TrackingNumbers matching the given number, ordered highest confidence first."""
    stripped = number.strip()
    possible_numbers: list[TrackingNumber] = []
    for tn_definition in DEFINITIONS:
        tracking_number = tn_definition.test(stripped)
        if tracking_number:
            possible_numbers.append(tracking_number)

    possible_numbers.sort(key=lambda tn: tn.confidence.rank, reverse=True)
    return possible_numbers


def search_tracking_numbers(
    text: str,
    *,
    mode: SearchMode = "valid",
    deduplicate: bool = True,
) -> list[TrackingNumber]:
    """Scans a block of text for tracking numbers.

    Args:
        text: Arbitrary text (e.g. email body, log, or message) to scan.
        mode: Filtering mode:
            - ``"strict"``: Only valid matches from definitions with a checksum validator.
              Minimizes false positives in free-form text.
            - ``"valid"`` (default): All valid matches (including couriers without check digits).
            - ``"all"``: All structural regex matches, even if checksum or additional
              validation fails.
        deduplicate: When True (default), collapses duplicate matches for the same
            normalized number + courier/product pair while preserving first-seen order.

    Returns:
        A list of matched TrackingNumber objects ordered by first appearance in ``text``.

    """
    if mode not in ("strict", "valid", "all"):
        raise ValueError(f"Unknown search mode: {mode!r}. Expected 'strict', 'valid', or 'all'.")

    matches: list[TrackingNumber] = []
    for tn_definition in DEFINITIONS:
        if mode == "strict" and tn_definition.checksum_validator is None:
            continue

        for match in tn_definition.search_regex.finditer(text):
            matched_text = match.group(0)
            raw = matched_text.strip()
            if not raw:
                continue
            leading_ws = len(matched_text) - len(matched_text.lstrip())
            start = match.start() + leading_ws
            end = start + len(raw)

            parsed = tn_definition.test(raw)
            if parsed is None:
                continue
            if mode in ("strict", "valid") and not parsed.valid:
                continue
            parsed.span = (start, end)
            matches.append(parsed)

    matches.sort(key=lambda tn: (tn.span[0] if tn.span is not None else 0, -tn.confidence.rank))

    if not deduplicate:
        return matches

    seen: set[tuple[str, str, str]] = set()
    results: list[TrackingNumber] = []
    for tn in matches:
        compact = "".join(tn.number.split())
        key = (compact, tn.courier.code, tn.product.name)
        if key in seen:
            continue
        seen.add(key)
        results.append(tn)

    return results


def get_definition(product_name: str) -> TrackingNumberDefinition | None:
    target = product_name.lower()
    for tn_definition in DEFINITIONS:
        if tn_definition.product.name.lower() == target or (
            tn_definition.product.id is not None and tn_definition.product.id.lower() == target
        ):
            return tn_definition

    return None


def generate_tracking_number(
    product_name: str,
    *,
    rng: random.Random | None = None,
    template: str | None = None,
) -> str:
    """Generates a valid synthetic tracking number for the given courier product name or ID.

    Args:
        product_name: Courier product name or spec ``id`` (case-insensitive), as accepted
            by :func:`get_definition`.
        rng: Optional :class:`random.Random` instance for deterministic generation.
        template: Optional valid tracking number matching the definition to use as the
            structural template.

    Returns:
        A valid tracking number string for the requested product.

    Raises:
        ValueError: If ``product_name`` does not match any known definition or ``template``
            does not match the definition.
    """
    definition = get_definition(product_name)
    if definition is None:
        raise ValueError(f"Unknown tracking number product: {product_name!r}")
    return definition.generate(rng=rng, template=template)


__all__ = [
    "DEFINITIONS",
    "TRACKING_NUMBER_DATA_COMMIT",
    "TRACKING_NUMBER_DATA_VERSION",
    "SearchMode",
    "generate_tracking_number",
    "get_definition",
    "get_tracking_number",
    "possible_tracking_number",
    "search_tracking_numbers",
]
