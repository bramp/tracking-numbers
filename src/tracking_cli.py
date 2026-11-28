from __future__ import annotations

import argparse
import json
import pprint
import re
import sys
from pathlib import Path

from tracking_numbers import (
    TRACKING_NUMBER_DATA_COMMIT,
    TRACKING_NUMBER_DATA_VERSION,
    search_tracking_numbers,
)
from tracking_numbers_codegen.spec import DEFAULT_COURIER_DIR, iter_courier_specs
from tracking_numbers_core.definition import TrackingNumberDefinition
from tracking_numbers_core.types import Courier

DIGITS_RE = re.compile(r"^(.*?)(\d+)$")


def generate_before(start: str, count: int, step: int = 1) -> list[str]:
    """Generate `count` values that come sequentially before `start`.

    The function finds the trailing digit run in `start`, and decrements it
    by `step` repeatedly producing `count` previous values. The numeric
    width (leading zeros) is preserved.
    """
    m = DIGITS_RE.match(start)
    if not m:
        raise ValueError("start value must end with a numeric serial")

    prefix, digits = m.group(1), m.group(2)
    width = len(digits)
    value = int(digits)

    results: list[str] = []
    for i in range(1, count + 1):
        new_val = value - i * step
        if new_val < 0:
            raise ValueError("numeric serial underflowed below 0")
        results.append(f"{prefix}{new_val:0{width}d}")

    return results


def generate_main(args: argparse.Namespace) -> int:
    """Handler for the 'generate' subcommand."""
    try:
        out = generate_before(args.start, args.count, step=args.step)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        json.dump(out, sys.stdout)
        sys.stdout.write("\n")
    else:
        sys.stdout.write(args.sep.join(out))
        if not args.sep.endswith("\n"):
            sys.stdout.write("\n")

    return 0


def debug_main(args: argparse.Namespace) -> int:
    """Handler for the 'debug' subcommand."""
    tracking_number = args.tracking_number
    found = False

    for spec in iter_courier_specs(args.courier_dir):
        courier = Courier(
            name=spec["name"],
            code=spec["courier_code"],
        )
        for tn_spec in spec["tracking_numbers"]:
            definition = TrackingNumberDefinition.from_spec(courier, tn_spec)
            result = definition.test(tracking_number)
            if result:
                found = True
                print(f"Courier: {courier.name} ({courier.code})")
                print("Result:")
                pprint.pprint(result.__dict__)

                # Are any of the validation errors related to the checksum?
                checksum_errors = [message for (error, message) in result.validation_errors if error == "checksum"]
                if checksum_errors:
                    print(f"Checksum errors found: {checksum_errors}")
                    if definition.checksum_validator and result.serial_number:
                        print(
                            f"Expected check digit: {definition.checksum_validator.compute_check_digit(result.serial_number)}",
                        )

    if not found:
        print("No matching courier definition found for this tracking number.")

    return 0


def scan_main(args: argparse.Namespace) -> int:
    """Handler for the 'scan' subcommand."""
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    elif args.text is not None:
        text = args.text
    else:
        text = sys.stdin.read()

    matches = search_tracking_numbers(text, mode=args.mode, deduplicate=not args.no_deduplicate)

    if args.json:
        payload = [
            {
                "number": tn.number,
                "courier": tn.courier.code,
                "courier_name": tn.courier.name,
                "product": tn.product.name,
                "valid": tn.valid,
                "has_checksum": tn.has_checksum,
                "confidence": tn.confidence.value,
                "tracking_url": tn.tracking_url,
            }
            for tn in matches
        ]
        json.dump(payload, sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        for tn in matches:
            status = "valid" if tn.valid else "invalid"
            print(f"{tn.courier.code}\t{tn.product.name}\t{tn.number}\t[{status}/{tn.confidence.value}]")

    return 0


def version_main(_args: argparse.Namespace) -> int:
    """Handler for the 'version' subcommand."""
    print(f"tracking_number_data v{TRACKING_NUMBER_DATA_VERSION} ({TRACKING_NUMBER_DATA_COMMIT})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A tool for working with tracking numbers.")
    subparsers = parser.add_subparsers(dest="command", required=True, help="Sub-command help")

    # --- Generate subcommand parser ---
    parser_generate = subparsers.add_parser("generate", help="Generate N tracking numbers before a starting value")
    parser_generate.add_argument("--start", "-s", required=True, help="Starting tracking number (must end with digits)")
    parser_generate.add_argument("--count", "-n", type=int, default=1, help="How many previous values to generate")
    parser_generate.add_argument("--step", type=int, default=1, help="Step between sequential values (default 1)")
    parser_generate.add_argument("--sep", help="Output separator (default newline)", default="\n")
    parser_generate.add_argument("--json", action="store_true", dest="json", help="Output results as a JSON array")
    parser_generate.set_defaults(func=generate_main)

    # --- Debug subcommand parser ---
    parser_debug = subparsers.add_parser("debug", help="Debug tracking number parser.")
    parser_debug.add_argument("tracking_number", help="Tracking number to debug")
    parser_debug.add_argument(
        "--courier-dir",
        "-b",
        default=DEFAULT_COURIER_DIR,
        help=f"Directory containing courier specs (default: {DEFAULT_COURIER_DIR})",
    )
    parser_debug.set_defaults(func=debug_main)

    # --- Scan subcommand parser ---
    parser_scan = subparsers.add_parser("scan", help="Scan a block of text for tracking numbers")
    parser_scan.add_argument("text", nargs="?", help="Text to scan (reads stdin if omitted and --file not given)")
    parser_scan.add_argument("--file", "-f", help="Path to a text file to scan")
    parser_scan.add_argument(
        "--mode",
        "-m",
        choices=["strict", "valid", "all"],
        default="valid",
        help="Match filtering mode (default: valid)",
    )
    parser_scan.add_argument(
        "--no-deduplicate",
        action="store_true",
        help="Do not deduplicate repeated matches",
    )
    parser_scan.add_argument("--json", action="store_true", help="Output results as JSON")
    parser_scan.set_defaults(func=scan_main)

    # --- Version subcommand parser ---
    parser_version = subparsers.add_parser("version", help="Show supported tracking_number_data version")
    parser_version.set_defaults(func=version_main)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
