# Changelog

All notable changes to this project will be documented in this file.

## Unreleased

### Added

- `TrackingNumberDefinition.generate(*, rng=None, template=None)` and top-level `generate_tracking_number(product_name, *, rng=None, template=None)` to synthesize format-preserving, checksum-valid tracking numbers for any courier definition (with optional deterministic `random.Random` seeding and structural template support).
- `ChecksumValidator.compute_check_digit(serial_number)` public method for computing expected check digits.
- `TrackingNumberDefinition.example_numbers` exposing deduplicated valid example numbers from `tracking_number_data`.
- Exact character `span` populated on matches returned by `search_tracking_numbers(...)`.
- Dependabot configuration for `uv`, GitHub Actions, and git submodules.

## 0.2.0 (2026-11-27)

First release of the [`bramp/tracking-numbers`](https://github.com/bramp/tracking-numbers) fork, incorporating all changes developed since forking from upstream in August 2025.

### Added

- **Updated courier definitions (`tracking_number_data` `v2.0.0`)**: Added YunExpress, GOFO Express, LaserShip (`1LSCX`), Old Dominion, Canpar, Purolator, Spee-Dee, Yodel, FedEx ASTRA, and rebuilt USPS IMpb definitions, with `TRACKING_NUMBER_DATA_VERSION` and `TRACKING_NUMBER_DATA_COMMIT` embedded at codegen time.
- **Additional checksum algorithms & alphanumeric support**:
  - Switched `SerialNumber` and `CheckDigit` from numeric-only to alphanumeric (`list[str]` / `str`).
  - Added `Luhn`, `Mod_37_36`, `Mod11`, `Damm`, and `Verhoeff` validators, plus `Mod10` `reverse`/`modulo` and configurable `Mod7`/`S10` options.
  - Added dedicated checksum validator unit tests and check-digit inspection for debugging.
- **Expanded parsing & disambiguation API**:
  - `get_tracking_number(number, validate=True)` now supports `validate=False` to return structural matches even when validation fails.
  - `possible_tracking_number(number)` returns all candidate matches across definitions ordered by confidence.
  - `get_definition(product_name)` matches by product name or spec `id` (case-insensitive).
- **Rich metadata extraction**: Exposed `match_data`, `additional`, `courier_info`, `service_type`, `Product.id`, and `Product.description`.
- **Text-scanning & confidence tiers**:
  - `search_tracking_numbers(text, mode="valid", deduplicate=True)` with `"strict"`, `"valid"`, and `"all"` modes, plus `TrackingNumberDefinition.search(text)`.
  - `Confidence` enum (`HIGH`, `MEDIUM`, `LOW`, `INVALID`) and `has_checksum` on `TrackingNumber`.
- **Unified CLI (`tracking_cli.py`)**: Added `debug`, `scan`, `generate`, and `version` subcommands.
- **Packaging & CI**: Refactored into `src/` layout (`tracking_numbers`, `tracking_numbers_core`, `tracking_numbers_codegen`), made codegen deterministic, modernized to Python 3.12+ PEP 621 / `hatchling`, and added GitHub Actions CI.

---

## 0.1.8 and earlier (upstream)

Forked from [`jcomo/tracking-numbers`](https://github.com/jcomo/tracking-numbers) at `v0.1.8` (2022-11-04). See the upstream repository's git history for changes prior to the fork.
