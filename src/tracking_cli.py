#!/usr/bin/env python3
import argparse
import json
import pprint
import re
import sys
from typing import List

from tracking_numbers_codegen.spec import iter_courier_specs
from tracking_numbers_core.definition import TrackingNumberDefinition
from tracking_numbers_core.types import Courier

DIGITS_RE = re.compile(r"^(.*?)(\d+)$")

DEFAULT_COURIER_DIR = "tracking-numbers/tracking_number_data/couriers"


def generate_before(start: str, count: int, step: int = 1) -> List[str]:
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

    results: List[str] = []
    for i in range(1, count + 1):
        new_val = value - i * step
        if new_val < 0:
            raise ValueError("numeric serial underflowed below 0")
        results.append(f"{prefix}{new_val:0{width}d}")

    return results


# TODO Change this to know more about the format of the number, and optionally only
#      generate valid numbers that match the checksum/definition.
#
def generate_main(args):
    """Handler for the 'generate' subcommand."""
    try:
        out = generate_before(args.start, args.count, step=args.step)
    except Exception as exc:  # keep it simple for CLI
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


def debug_main(args):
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
                            f"Expected check digit: {definition.checksum_validator._check_digit(result.serial_number)}",
                        )

    if not found:
        print("No matching courier definition found for this tracking number.")

    return 0


def main(argv: List[str] | None = None) -> int:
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

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
