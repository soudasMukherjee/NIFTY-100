from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_no_hardcoded_sprint1_paths():
    forbidden = "c:/" + "nifty100_sprint1"
    offenders: list[str] = []
    for py_file in list(ROOT.glob("*.py")) + list((ROOT / "src").rglob("*.py")):
        text = py_file.read_text(encoding="utf-8", errors="ignore").lower()
        if forbidden in text:
            offenders.append(str(py_file.relative_to(ROOT)))
    assert offenders == [], f"Hardcoded paths found in: {offenders}"


def test_verify_xlsx_parses_cleanly():
    xlsx_script = ROOT / "_verify_xlsx.py"
    assert xlsx_script.exists(), "_verify_xlsx.py should exist"
    source = xlsx_script.read_text(encoding="utf-8")
    ast.parse(source)


def test_requirements_includes_all_src_packages():
    req_text = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    for pkg in ("matplotlib", "numpy", "pydantic"):
        assert pkg in req_text, f"{pkg} missing from requirements.txt"
