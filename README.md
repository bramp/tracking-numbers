# tracking-numbers

A Python library that parses, validates, and scans shipping tracking numbers with zero runtime dependencies.
The definitions are code-generated from [`jkeen/tracking_number_data`](https://github.com/jkeen/tracking_number_data/).

> **Note:** This is a fork of [`jcomo/tracking-numbers`](https://github.com/jcomo/tracking-numbers), maintained at [`bramp/tracking-numbers`](https://github.com/bramp/tracking-numbers) and updated to `tracking_number_data` `v2.0.0`. It adds additional checksum algorithms, free-form text scanning modes, confidence scoring, rich metadata extraction, an expanded API and CLI, and modernized Python 3.12+ packaging — see [What's New in This Fork](#whats-new-in-this-fork) at the end of this document for full details.

## Supported `tracking_number_data` Version

- **Currently built from:** [`bramp/tracking_number_data`](https://github.com/bramp/tracking_number_data/) (fork of [`jkeen/tracking_number_data`](https://github.com/jkeen/tracking_number_data/) **`v2.0.0`**)
- **Fork-first workflow:** For faster iteration, courier additions and fixes are landed in our `bramp/tracking_number_data` fork (`fork` remote) first so `tracking-numbers` can consume them immediately, while we also aim to submit clean cherry-picked PRs upstream to `jkeen/tracking_number_data` (`origin` remote).
- **Runtime inspection:** `TRACKING_NUMBER_DATA_VERSION` and `TRACKING_NUMBER_DATA_COMMIT` are embedded during code generation and exported from `tracking_numbers`, or printed via `tracking_cli.py version`.

```python
from tracking_numbers import TRACKING_NUMBER_DATA_COMMIT, TRACKING_NUMBER_DATA_VERSION

print(f"tracking_number_data v{TRACKING_NUMBER_DATA_VERSION} ({TRACKING_NUMBER_DATA_COMMIT})")
# => tracking_number_data v2.0.0 (03af203)
```

## Why?

The typical shipping tracking number has a lot of data encoded within.
While some couriers share similar logic (serial number, check digit, etc), others have entirely different ways of representing tracking numbers.

Instead of hand-rolling parsing code for all of these cases, [`tracking_number_data`](https://github.com/jkeen/tracking_number_data/) serves as a language-agnostic source of knowledge for various couriers and their shipping products.

This library uses that data to code-generate Python bindings for parsing tracking numbers.
The library itself has no external runtime dependencies and can decode tracking data without an API or external data source at runtime.

## Installation

Install directly from GitHub with `pip` or `uv`:

```sh
pip install git+https://github.com/bramp/tracking-numbers.git
```

```sh
uv add git+https://github.com/bramp/tracking-numbers.git
```

For local development:

```sh
git clone --recurse-submodules https://github.com/bramp/tracking-numbers.git
cd tracking-numbers
uv sync
```

## Usage

Here are the main public functions:

### `get_tracking_number(number, validate=True)`

Parses `number` (stripping whitespace and normalizing case) and returns the first matching `TrackingNumber`, or `None` if no match is found.
Pass `validate=False` to return structural matches even if checksum or additional validation fails.

```python
from tracking_numbers import get_tracking_number

tracking_number = get_tracking_number("1ZY0X1930320121606", validate=False)

# => TrackingNumber(
#       number='1ZY0X1930320121606',
#       courier=Courier(code='ups', name='UPS'),
#       product=Product(name='UPS'),
#       serial_number=['6', '0', '5', '1', '9', '3', '0', '3', '2', '0', '1', '2', '1', '6', '0'],
#       tracking_url='https://wwwapps.ups.com/WebTracking/track?track=yes&trackNums=1ZY0X1930320121606',
#       match_data={...},
#       additional={...},
#       validation_errors=[('checksum', 'Checksum validation failed')],
#    )
# tracking_number.valid -> False
```

### `possible_tracking_number(number)`

Returns a list of all `TrackingNumber` matches across all courier definitions (including invalid matches), sorted highest confidence first (`high` > `medium` > `low` > `invalid`). Useful when tracking number formats overlap or for debugging:

```python
from tracking_numbers import Confidence, possible_tracking_number

matches = possible_tracking_number("9400111206206406260787")
high_confidence = [m for m in matches if m.confidence is Confidence.HIGH]
```

Each `TrackingNumber` exposes `has_checksum: bool` and `confidence: Confidence`:

- `Confidence.HIGH`: Validated with a checksum (and any required additional lookups).
- `Confidence.MEDIUM`: Valid, no checksum validator, with a distinctive carrier prefix (e.g. `TBA`, `1LS`, `YT`, `GFUS`, `SP`, `JJD`).
- `Confidence.LOW`: Valid, no checksum validator, generic numeric/alphanumeric format (e.g. bare 14-digit DHL E-Commerce).
- `Confidence.INVALID`: Structural regex match that failed checksum or additional validation.

If the input contained lowercase letters (requiring case normalization), its confidence is stepped down by one tier (`high` → `medium`, `medium` → `low`).

### `search_tracking_numbers(text, *, mode="valid", deduplicate=True)`

Scans a block of free-form text (such as an email body, log, or message) and returns matched `TrackingNumber` objects ordered by first appearance:

- `mode="strict"`: Only valid matches from definitions that have a checksum validator (minimizes false positives in prose).
- `mode="valid"` (default): All valid matches, including couriers without check digits (e.g., Amazon Logistics, LaserShip, YunExpress).
- `mode="all"`: All structural regex matches, including those failing checksum or additional validation.

```python
from tracking_numbers import search_tracking_numbers

text = "UPS: 1Z999AA10123456784, Amazon: TBA123456789012"
strict_matches = search_tracking_numbers(text, mode="strict")  # [UPS]
valid_matches = search_tracking_numbers(text, mode="valid")  # [UPS, Amazon]
```

### `get_definition(product_name)`

Given a product name or spec `id` (case-insensitive), returns the associated `TrackingNumberDefinition`.
You can call `definition.test(number)` to parse a single number, `definition.search(text)` to scan a block of text for that specific product, or `definition.generate(rng=..., template=...)` to synthesize a valid tracking number.

```python
from tracking_numbers import get_definition

ups_definition = get_definition("UPS")
tracking_number = ups_definition.test("1ZY0X1930320121606")
```

### `generate_tracking_number(product_name, *, rng=None, template=None)`

Synthesizes a valid tracking number (including recomputed check digit) for the given courier product name or spec `id`.
Pass a seeded `random.Random` instance via `rng` for deterministic output, and optionally `template` to preserve a specific length or fixed fields (such as service type):

```python
import random
from tracking_numbers import generate_tracking_number

fake_ups = generate_tracking_number("UPS", rng=random.Random(42))
```

### Additional Metadata (`courier_info` & `service_type`)

When a courier spec defines lookup tables (such as S10 international postal numbers or USPS service types), `TrackingNumber` exposes them via `additional`, `courier_info`, and `service_type`:

```python
from tracking_numbers import get_tracking_number

tn = get_tracking_number("RB123456785GB")
tn.courier_info
# => {'code': 's10', 'name': 'Royal Mail Group plc', 'country': 'Great Britain', ...}
tn.service_type
# => {'code': 'RB', 'name': 'Letter Post Registered', 'description': 'Prepaid first-class mail.'}
```

## CLI Tool

A helper CLI is provided in `src/tracking_cli.py`:

```sh
# Show embedded tracking_number_data version and commit
uv run python src/tracking_cli.py version

# Inspect how a tracking number matches against all courier specs (including expected check digit)
uv run python src/tracking_cli.py debug 1ZY0X1930320121606

# Scan a block of text (or --file PATH / stdin) for tracking numbers
uv run python src/tracking_cli.py scan --mode strict "Shipped via 1Z999AA10123456784"

# Generate sequential tracking numbers before a starting value
uv run python src/tracking_cli.py generate --start 9400111206206406260787 --count 5
```

## Updating the definitions

The upstream [`tracking_number_data`](https://github.com/jkeen/tracking_number_data/) submodule is
periodically updated. To regenerate the definitions:

```sh
# Fetch the latest tracking_number_data
git submodule update --remote tracking_number_data

# Regenerate src/tracking_numbers/_generated.py
uv run python -m tracking_numbers_codegen.main

# Lint, type-check, and test
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run pytest
```

## Testing

The test suite dynamically generates `pytest` cases from every courier JSON spec in `tracking_number_data`, including:

- Valid and invalid spec test numbers
- Check-digit mutation tests (verifying every checksummed format rejects a mutated `CheckDigit`, including mid-number check digits like FedEx ASTRA)
- Prose search tests (verifying every valid spec number is found via `definition.search(...)`)
- Unit tests for all checksum algorithms (`S10`, `Mod7`, `Mod10`, `Mod11`, `Mod_37_36`, `Luhn`, `SumProductWithWeightsAndModulo`, `Damm`, `Verhoeff`), text-scanning modes, confidence scoring, codegen determinism, additional metadata extraction, edge cases, and the CLI:

```sh
uv run pytest
```

## What's New in This Fork

Compared to upstream [`jcomo/tracking-numbers`](https://github.com/jcomo/tracking-numbers), this fork adds:

- **Additional checksum algorithms & spec options**:
  - `Mod_37_36` (alphanumeric check digits with configurable modulo/alphabet, used by DPD)
  - `Luhn` (used by Purolator, Old Dominion)
  - `Mod10(..., reverse=True)` and configurable `modulo` (used by USPS IMpb N)
  - `Mod11` (weighted modulo-11 check digits), `Damm`, and `Verhoeff` validators
  - Configurable `modulo` / `weightings` on `Mod7` and `S10`
  - Alphanumeric `SerialNumber` (`list[str]`) and alphanumeric check digit support
- **Text-scanning API with filtering modes**:
  - `search_tracking_numbers(text, mode="valid", deduplicate=True)` scans free-form text (emails, logs, messages) for tracking numbers in `"strict"` (checksummed only), `"valid"` (all valid matches), or `"all"` (structural matches including invalid) modes
  - `TrackingNumberDefinition.search(text)` scans text for a single courier/product definition
- **Rich metadata extraction**:
  - `Product.id` and `Product.description` populated from `tracking_number_data`
  - `TrackingNumber.match_data` exposes named regex capture groups (`ServiceType`, `DestinationZip`, `ShipperId`, etc.)
  - `TrackingNumber.additional` resolves and validates spec lookup tables (e.g., S10 country / postal operator and service types)
  - `TrackingNumber.courier_info` merges base courier fields with resolved `Courier` lookup metadata (name, country, URL)
  - `TrackingNumber.service_type` combines captured `ServiceType` codes with resolved `Service Type` metadata
- **Expanded public API**:
  - `get_tracking_number(number, validate=True)` supports `validate=False` for structural matches and normalizes input (`.strip().upper()`, case-insensitive matching)
  - `possible_tracking_number(number)` returns all matching definitions (valid or invalid) for disambiguation or debugging
  - `get_definition(product_name_or_id)` matches by product name or `id` (case-insensitive)
  - `generate_tracking_number(product_name, *, rng=None, template=None)` and `TrackingNumberDefinition.generate(...)` synthesize format-preserving, checksum-valid tracking numbers for any courier definition
  - `ChecksumValidator.compute_check_digit(serial_number)` exposes public check-digit computation
  - `TRACKING_NUMBER_DATA_VERSION` and `TRACKING_NUMBER_DATA_COMMIT` constants
- **CLI tool (`tracking_cli.py`)**:
  - `debug <tracking_number>` tests a number against all courier specs and prints match details, validation errors, and expected check digits
  - `scan [text | --file PATH] [--mode strict|valid|all] [--json]` scans a block of text or file for tracking numbers
  - `generate --start <number> --count <N>` generates sequential preceding tracking numbers
  - `version` prints the embedded `tracking_number_data` version and commit
- **Modernized Python 3.12+ codebase & clean package layout**:
  - Split into `tracking_numbers`, `tracking_numbers_core`, and `tracking_numbers_codegen` (removing circular dependencies and deterministic alphabetical codegen)
  - Migrated packaging to PEP 621 / `hatchling` (`pyproject.toml`) with modern type annotations
- **Up-to-date courier definitions (`tracking_number_data` v2.0.0)**:
  - Includes newer couriers and formats such as YunExpress, GOFO Express, LaserShip (`1LSCX`), Old Dominion, Canpar, Purolator, Spee-Dee, Yodel, FedEx ASTRA, and rebuilt USPS IMpb definitions
