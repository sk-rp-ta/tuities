"""Packaging / entry-point smoke tests."""

import importlib
import subprocess
import sys

import tuities


def test_public_api() -> None:
    assert hasattr(tuities, "Tuities")
    assert callable(tuities.main)


def test_dunder_main_is_importable() -> None:
    module = importlib.import_module("tuities.__main__")
    assert module.main is tuities.main


def test_package_imports_in_fresh_interpreter() -> None:
    result = subprocess.run(
        [sys.executable, "-c", "import tuities; print(tuities.Tuities.TITLE)"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "Tuities"
