from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

#: Arbitrary key/value metadata extracted from a tracking number (e.g. regex match
#: groups such as ``{"ServiceType": "03"}`` or lookup-table attributes like
#: ``{"name": "Ground", "country": "US"}``).
Info = dict[str, Any]

#: Raw JSON dictionary loaded from a ``tracking_number_data`` courier spec file
#: (e.g. ``couriers/ups.json``) describing regexes, validation, and lookup tables.
Spec = dict[str, Any]

#: Ordered list of individual digit strings forming the tracking number's serial
#: portion before checksum calculation (e.g. ``["6", "0", "5", ...]``).
SerialNumber = list[str]

#: Validation failure as ``(error_code, human_readable_message)``.
ValidationError = tuple[str, str]


class Confidence(StrEnum):
    """Confidence tier for a parsed TrackingNumber."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INVALID = "invalid"

    @property
    def rank(self) -> int:
        return _CONFIDENCE_RANK[self]

    def downgrade(self) -> Confidence:
        """Steps confidence down by one tier (used when input required case normalization)."""
        if self is Confidence.HIGH:
            return Confidence.MEDIUM
        if self is Confidence.MEDIUM:
            return Confidence.LOW
        return self


_CONFIDENCE_RANK: dict[Confidence, int] = {
    Confidence.HIGH: 3,
    Confidence.MEDIUM: 2,
    Confidence.LOW: 1,
    Confidence.INVALID: 0,
}


@dataclass
class Product:
    name: str
    id: str | None = None
    description: str | None = None


@dataclass
class Courier:
    code: str
    name: str


@dataclass
class TrackingNumber:
    number: str
    courier: Courier
    product: Product
    serial_number: SerialNumber | None
    tracking_url: str | None
    match_data: Info
    additional: dict[str, Info]
    validation_errors: list[ValidationError]
    has_checksum: bool = False
    confidence: Confidence = Confidence.LOW
    span: tuple[int, int] | None = None

    @property
    def valid(self) -> bool:
        return not self.validation_errors

    @property
    def courier_info(self) -> Info:
        """Provides information about the courier.

        Returns:
            Info: A dictionary containing courier information. Typical fields
            include "country", "courier", and "courier_url".

        """
        # Start with dataclass fields
        info: Info = {
            "code": self.courier.code,
            "name": self.courier.name,
        }
        # Merge in additional fields if present
        additional = self.additional.get("Courier", {})
        for k, v in additional.items():
            if v is None:
                continue
            if k == "courier":
                info["name"] = v
            elif k == "courier_url":
                info["url"] = v
            else:
                info[k] = v
        return info

    @property
    def service_type(self) -> Info:
        """Provides additional information about the service type.

        Returns:
            Info: A dictionary containing service type information. Typical fields
            include "name", and "description".

        """
        return {"code": self.match_data.get("ServiceType")} | self.additional.get(
            "Service Type",
            {},
        )


def to_int(serial_number: SerialNumber) -> int:
    return int("".join(map(str, serial_number)))
