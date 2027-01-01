"""Write the tables in docs/VERIFICATION-CROSSWALK.md from crosswalk/verification.csv and crosswalk/repo-practice.csv.

python tools/build_verification.py
"""
import csv
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "VERIFICATION-CROSSWALK.md"
CROSSWALK = ROOT / "crosswalk"
STATUSES = ("tested", "partly", "not covered")


def rows(name: str) -> list:
    return list(csv.DictReader((CROSSWALK / name).open(encoding="utf-8")))


def index() -> dict:
    return json.loads((CROSSWALK / "standards-index.json").read_text(encoding="utf-8"))


def table(head: list, body: list) -> str:
    return "\n".join(["| " + " | ".join(r) + " |" for r in [head, ["---"] * len(head), *body]])


def result(r: dict) -> str:
    """What we found, what is still missing, and the experiments behind it."""
    said = ". ".join(x.rstrip(".") for x in (r["finding"], r["missing"] and "**Missing:** " + r["missing"]) if x)
    return (said + (". " if said else "") + " ".join(f"`{e}`" for e in r["evidence"].split(";") if e)).strip()


def tables() -> dict:
    found, idx = rows("verification.csv"), index()
    out = {}
    is_c9 = lambda r: r["standard"] == "AISVS" and r["ref"].startswith("9.")
    groups = {"aisvs-9": [r for r in found if is_c9(r)], "aisvs-other": [r for r in found if r["standard"] == "AISVS" and not is_c9(r)],
              "asvs": [r for r in found if r["standard"] == "ASVS"], "cwe": [r for r in found if r["standard"] == "CWE"]}
    for name, group in groups.items():
        if name == "cwe":
            body = [[r["ref"], r["topic"], r["status"], result(r)] for r in group]
            out[name] = table(["CWE", "In plain words", "Status", "What we found"], body)
        else:
            levels = idx[group[0]["standard"]]["levels"]
            body = [[r["ref"], str(levels[r["ref"]]), r["topic"], r["status"], result(r)] for r in group]
            out[name] = table(["ID", "Level", "In plain words", "Status", "What we found"], body)
    titles = {"aisvs-9": "AISVS chapter 9, all of it", "aisvs-other": "AISVS, other chapters (selected)", "asvs": "ASVS (selected)", "cwe": "CWE (selected)"}
    out["counts"] = table(["Standard", *(s.capitalize() for s in STATUSES)],
                          [[titles[n], *(str(Counter(r["status"] for r in g)[s]) for s in STATUSES)] for n, g in groups.items()])
    out["practice"] = table(["Standard", "ID", "In plain words", "Status", "Where it stands"],
                            [[r["standard"], r["ref"], r["topic"], r["status"], result(r | {"evidence": ""}).strip()
                              + (f" [Evidence](../{r['evidence']})" if r["evidence"] else "")] for r in rows("repo-practice.csv")])
    return out


def render(text: str) -> str:
    for name, body in tables().items():
        text, n = re.subn(rf"(<!-- {name} -->\n).*?(<!-- /{name} -->)", lambda m: m[1] + body + "\n" + m[2], text, flags=re.S)
        assert n == 1, name
    return text


if __name__ == "__main__":
    DOC.write_text(render(DOC.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    print("wrote", DOC.relative_to(ROOT))
