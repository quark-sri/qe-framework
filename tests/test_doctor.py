"""Tests for the AQEF doctor (aqef-kit/bots/doctor.py)."""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "aqef-kit"
sys.path.insert(0, str(KIT / "bots"))
from doctor import check, main  # noqa: E402


def missing(results):
    return [item.split(" (")[0] for _, ok, item, _ in results if not ok]


@pytest.fixture
def adopter(tmp_path):
    """A repo set up as in the README quick start, with SPEC-142 as its first feature."""
    for part in (".aqef", "domain", "bots", "schemas"):
        shutil.copytree(KIT / part, tmp_path / part, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(KIT / "AGENTS.md", tmp_path / "AGENTS.md")
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    shutil.copy(KIT / "ci" / "github-actions.yml", tmp_path / ".github" / "workflows" / "aqef.yml")
    shutil.copy(KIT / "templates" / "CODEOWNERS.example", tmp_path / ".github" / "CODEOWNERS")
    for part in ("tests", "specs"):
        shutil.copytree(ROOT / "examples" / "spec-142" / part, tmp_path / part)
    return tmp_path


def test_a_complete_setup_has_nothing_missing(adopter):
    assert missing(check(adopter, ["tests"])) == []


def test_an_empty_repo_misses_everything(tmp_path):
    assert missing(check(tmp_path, ["tests"])) == [
        "Config .aqef/config.yaml exists", "CODEOWNERS owns .aqef/", "AGENTS.md has the AQEF section",
        "Capabilities have a tier from the config", "Tests have @cap, @level and @req or @nfr",
        "The Test Guard runs in CI", "The PR gate runs in CI", "Specs have criterion IDs",
        "Specs have a red run as JUnit XML"]


def test_each_gap_names_its_fix(adopter):
    (adopter / "tests" / "test_new.py").write_text("def test_untagged():\n    assert True\n", encoding="utf-8")
    (adopter / "specs" / "SPEC-142" / "runs" / "1-red.xml").unlink()
    cap = adopter / "domain" / "capabilities" / "payments.refund.md"
    cap.write_text(cap.read_text(encoding="utf-8").replace("tier: t1", "tier: t9"), encoding="utf-8")
    (adopter / ".aqef" / "config.yaml").write_text("config_version: 2\nnot_a_key: 1\n", encoding="utf-8")
    fixes = {item.split(" (")[0]: fix for _, ok, item, fix in check(adopter, ["tests"]) if not ok}
    assert fixes["Config .aqef/config.yaml is valid"].startswith("fix the config")
    assert fixes["Capabilities have a tier from the config"] == "set a tier on: payments.refund"
    assert fixes["Tests have @cap, @level and @req or @nfr"].startswith("tag tests/test_new.py::test_untagged")
    assert fixes["Specs have a red run as JUnit XML"].endswith("for: SPEC-142")


def test_cli_prints_the_setup_and_the_manual_checks(adopter, capsys):
    assert main(["--root", str(adopter)]) == 0
    out = capsys.readouterr().out
    assert "Level 1 setup: complete" in out and "Level 2 setup: complete" in out
    assert "Require review from Code Owners" in out
