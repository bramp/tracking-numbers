from __future__ import annotations

import json
import os.path
import re
import subprocess
from collections.abc import Iterator
from os import listdir
from pathlib import Path

from tracking_numbers_core.definition import TrackingNumberDefinition
from tracking_numbers_core.types import Courier, Spec

DEFAULT_COURIER_DIR = str(Path(__file__).resolve().parents[2] / "tracking_number_data" / "couriers")

TestCase = tuple[TrackingNumberDefinition, str, bool]

_CHANGELOG_VERSION_RE = re.compile(r"^#\s+\[?v?(\d+\.\d+\.\d+(?:[-+][^\s\]]+)?)\]?", re.MULTILINE)


def get_tracking_number_data_version(courier_dir: str) -> tuple[str, str]:
    """Determines the (version, commit) of the tracking_number_data directory.

    Reads the latest release version from CHANGELOG.md (falling back to package.json
    or ``"unknown"``) and the short git commit SHA if available.
    """
    data_root = Path(courier_dir).resolve().parent
    version = "unknown"

    changelog_path = data_root / "CHANGELOG.md"
    if changelog_path.is_file():
        match = _CHANGELOG_VERSION_RE.search(changelog_path.read_text(encoding="utf-8"))
        if match:
            version = match.group(1)

    if version == "unknown":
        pkg_json = data_root / "package.json"
        if pkg_json.is_file():
            try:
                data = json.loads(pkg_json.read_text(encoding="utf-8"))
                if isinstance(data.get("version"), str):
                    version = data["version"]
            except (json.JSONDecodeError, OSError):
                pass

    commit = "unknown"
    try:
        proc = subprocess.run(
            ["git", "-C", str(data_root), "rev-parse", "--short", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        commit = proc.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        pass

    return version, commit


def iter_courier_specs(base_dir: str) -> Iterator[Spec]:
    for filename in sorted(listdir(base_dir)):
        if not filename.endswith(".json"):
            continue
        path = os.path.join(base_dir, filename)
        with open(path, encoding="utf-8") as f:
            yield json.load(f)


def iter_definitions(
    courier_spec: Spec,
) -> Iterator[tuple[TrackingNumberDefinition, Spec]]:
    courier = Courier(
        name=courier_spec["name"],
        code=courier_spec["courier_code"],
    )

    for tn_spec in courier_spec["tracking_numbers"]:
        definition = TrackingNumberDefinition.from_spec(courier, tn_spec)
        yield definition, tn_spec


def iter_test_cases(courier_spec: Spec) -> list[TestCase]:
    test_cases: list[TestCase] = []
    for definition, tn_spec in iter_definitions(courier_spec):
        test_numbers = tn_spec.get("test_numbers")
        if not test_numbers:
            continue

        valid_numbers = test_numbers.get("valid", [])
        for valid_number in valid_numbers:
            test_cases.append((definition, valid_number, True))

        invalid_numbers = test_numbers.get("invalid", [])
        for invalid_number in invalid_numbers:
            test_cases.append((definition, invalid_number, False))

    return test_cases
