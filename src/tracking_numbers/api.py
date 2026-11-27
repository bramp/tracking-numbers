from typing import List, Optional

from tracking_numbers_core.definition import TrackingNumberDefinition
from tracking_numbers_core.types import TrackingNumber

from tracking_numbers._generated import DEFINITIONS


def get_tracking_number(number: str, validate=True) -> Optional[TrackingNumber]:
    """Returns a TrackingNumber that matches the given number.

    Args:
        number (str): The tracking number to match.
        validate (bool, optional): Whether to validate the tracking number (e.g
        checksum and other rules). Defaults to True.

    Returns:
        Optional[TrackingNumber]: The matching TrackingNumber, or None if no match is found.

    """
    normalized = number.strip().upper()
    for tn_definition in DEFINITIONS:
        tracking_number = tn_definition.test(normalized)
        if tracking_number and (not validate or tracking_number.valid):
            return tracking_number

    return None


def possible_tracking_number(number: str) -> List[TrackingNumber]:
    """Returns a list of TrackingNumbers that match the given number."""
    normalized = number.strip().upper()
    possible_numbers = []
    for tn_definition in DEFINITIONS:
        tracking_number = tn_definition.test(normalized)
        if tracking_number:
            possible_numbers.append(tracking_number)

    return possible_numbers


def get_definition(product_name: str) -> Optional[TrackingNumberDefinition]:
    for tn_definition in DEFINITIONS:
        if tn_definition.product.name.lower() == product_name.lower():
            return tn_definition

    return None
