"""The verification crosswalk cites real requirements, real experiments and real numbers."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import build_verification as bv  # noqa: E402

ROWS, INDEX = bv.rows("verification.csv"), bv.index()
REPORTS = ROOT / "site" / "data" / "reports"


def reports_for(test_id: str) -> list:
    found = json.loads((REPORTS / "index.json").read_text(encoding="utf-8"))["reports"]
    return [r["run_id"] for r in found if r["kind"] == "result" and f"{r['item']}/{r['experiment']}".lower() == test_id]


def test_every_row_cites_a_requirement_that_exists_once():
    known = {"AISVS": INDEX["AISVS"]["levels"], "ASVS": INDEX["ASVS"]["levels"], "CWE": INDEX["CWE"]["entries"]}
    assert all(r["ref"] in known[r["standard"]] for r in ROWS)
    assert len({(r["standard"], r["ref"]) for r in ROWS}) == len(ROWS)
    assert not any("DEPRECATED" in e["name"] or e["mapping"] in ("Discouraged", "Prohibited") for e in INDEX["CWE"]["entries"].values())


def test_the_agent_chapter_is_listed_in_full():
    assert {r["ref"] for r in ROWS if r["standard"] == "AISVS" and r["ref"].startswith("9.")} == {k for k in INDEX["AISVS"]["levels"] if k.startswith("9.")}


def test_status_matches_the_evidence():
    for r in ROWS:
        assert r["status"] in bv.STATUSES
        if r["status"] == "not covered":
            assert not r["evidence"] and not r["finding"] and r["missing"], r["ref"]
        else:
            assert r["finding"] and all(reports_for(e) for e in r["evidence"].split(";")), r["ref"]
        if r["status"] == "partly":
            assert r["missing"], r["ref"]


@pytest.mark.parametrize("row", [r for r in ROWS if re.search(r"\d+ of \d+", r["finding"])], ids=lambda r: r["ref"])
def test_quoted_numbers_are_in_the_cited_results(row):
    saved = " ".join(str(p["result"]) for e in row["evidence"].split(";") for run in reports_for(e)
                     for p in json.loads((REPORTS / f"{run}.json").read_text(encoding="utf-8"))["pass_bar"])
    for k, n in re.findall(r"(\d+) of (\d+)", row["finding"]):
        assert re.search(rf"(?<!\d){k}(?:/| of ){n}(?!\d)", saved), f"{k} of {n}"


def test_repository_practices_point_at_files_that_exist():
    for r in bv.rows("repo-practice.csv"):
        assert r["ref"] in (INDEX["SSDF"]["tasks"] if r["standard"] == "SSDF" else INDEX["SLSA"]["tracks"])
        assert r["status"] in ("done", "partly", "gap") and (r["status"] == "gap" or (ROOT / r["evidence"]).is_file())
        assert r["status"] == "done" or r["missing"]


def test_the_page_matches_the_data():
    text = bv.DOC.read_text(encoding="utf-8")
    assert bv.render(text) == text, "run python tools/build_verification.py"
