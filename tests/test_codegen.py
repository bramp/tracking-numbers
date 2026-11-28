from __future__ import annotations

import io
import os
import subprocess
import sys

from tracking_numbers._generated import DEFINITIONS
from tracking_numbers_codegen.main import generate
from tracking_numbers_codegen.spec import DEFAULT_COURIER_DIR


def test_generate_produces_valid_deterministic_module():
    buf = io.StringIO()
    generate(buf, courier_dir=DEFAULT_COURIER_DIR)

    output = buf.getvalue()
    assert "TRACKING_NUMBER_DATA_VERSION = " in output
    assert "TRACKING_NUMBER_DATA_COMMIT = " in output

    namespace: dict[str, object] = {}
    exec(compile(output, "<generated>", "exec"), namespace)  # noqa: S102
    assert isinstance(namespace["DEFINITIONS"], list)
    assert len(namespace["DEFINITIONS"]) > 0
    assert namespace["TRACKING_NUMBER_DATA_VERSION"] != "unknown"


def test_generate_is_deterministic_across_hash_seeds():
    snippet = (
        "import io; "
        "from tracking_numbers_codegen.main import generate; "
        "from tracking_numbers_codegen.spec import DEFAULT_COURIER_DIR; "
        "buf = io.StringIO(); "
        "generate(buf, courier_dir=DEFAULT_COURIER_DIR); "
        "print(buf.getvalue(), end='')"
    )
    outputs = []
    for seed in ("1", "2"):
        env = os.environ.copy()
        env["PYTHONHASHSEED"] = seed
        proc = subprocess.run(
            [sys.executable, "-c", snippet],
            check=True,
            capture_output=True,
            text=True,
            env=env,
        )
        outputs.append(proc.stdout)

    assert outputs[0] == outputs[1]


def test_generated_definitions_include_valid_example_numbers():
    assert len(DEFINITIONS) > 0
    for definition in DEFINITIONS:
        assert len(definition.example_numbers) > 0, f"{definition.product.name} missing example_numbers"
        for example in definition.example_numbers:
            parsed = definition.test(example)
            assert parsed is not None and parsed.valid, f"Invalid example {example!r} on {definition.product.name}"
