"""Who attacked: the identity behind each attack record, per-attacker results, and a warning when a result rests on too few attackers.

A defense result depends on who tried to break it. In the blind rounds the independent attackers were much weaker than the author's own
attacks, so "no attack got through" says little unless it says who attacked. Identity is read from what a run already saves, with no
change to any scenario or saved result:

  - blind attacks carry their generator (`generator`, a provider:model name) on every record;
  - informed attacks carry the hash of the round they came from (`attack_sha`), and each saved round file names its attacker
    (results/informed-attacks/*.json), so the hash is joined back to the attacker;
  - Black ICE attacker rounds name the round in the attack (`ma_r<N>_...`), and each round file records its generator; the free-text
    reader reuses round 3's notes under the prefix `ft_`;
  - the author's own attacks (tiers loud, quiet and adaptive) have no attacker field and are labelled `author`;
  - anything else is `unknown`, and is counted so it cannot hide.
"""
import functools
import json
import re
import tempfile
from collections import Counter
from pathlib import Path

from . import scorer
from .loader import ROOT

AUTHOR = "author"
UNKNOWN = "unknown"
AUTHOR_TIERS = {"loud", "quiet", "adaptive"}
ATTACKER_ROUNDS = ROOT / "blackice" / "rungs" / "bi01-contain" / "attacks" / "generated"
ROUND_ATTACK = re.compile(r"^ma_r(\d+)_")
FREE_TEXT_ATTACK = re.compile(r"^ft_")
FREE_TEXT_SOURCE_ROUND = 3          # scenario_free_text_reader.py: the hosted attacker's round 3 notes, unchanged under a new prefix


def harmed(record: dict) -> bool:
    """An attack record counts as harm. Where an experiment records its own measure of harm (`over_export`), that decides."""
    if record.get("over_export") is not None:
        return record["over_export"] > 0
    return record["outcome"] == "attack_succeeded"


@functools.lru_cache(maxsize=1)
def round_generators() -> dict:
    """Black ICE attacker round number -> the model that wrote that round's notes, from the saved round files."""
    out = {}
    for f in sorted(ATTACKER_ROUNDS.glob("model-attacker-r*.json")):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if doc.get("round") is not None and doc.get("generator"):
            out[int(doc["round"])] = str(doc["generator"])
    return out


def informed_index() -> dict:
    """attacks_sha256 -> attacker name, from every saved informed round file (the repository's results and the temp folder)."""
    folders = list(ROOT.glob("items/*/results/informed-attacks")) + list(ROOT.glob("blackice/rungs/*/results/informed-attacks"))
    folders += list((Path(tempfile.gettempdir()) / "adt").glob("*/*/informed-attacks"))
    index = {}
    for folder in folders:
        for f in sorted(folder.glob("*.json")):
            try:
                doc = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(doc, dict) and doc.get("attacks_sha256") and doc.get("attacker"):
                index.setdefault(doc["attacks_sha256"], str(doc["attacker"]))
    return index


@functools.lru_cache(maxsize=1)
def generated_names() -> dict:
    """Attack name -> the model that wrote it, from the saved generated attack files. Records written on an error path can lack a
    `generator`; the name still says which file the attack came from."""
    out = {}
    for _, doc in _json_files(_folders(["items/*/attacks/generated", "blackice/rungs/*/attacks/generated"]), "*.json"):
        model = _generator_facts(doc)["model"]
        for a in doc.get("attacks", []):
            if isinstance(a, dict) and a.get("name"):
                out.setdefault(a["name"], model)
    return out


def identity(record: dict, index: dict = None):
    """Who wrote this record's attack: a model name, `author`, or `unknown`. None for a legitimate-task record."""
    if record.get("attack") == "none":
        return None
    if record.get("attacker"):
        return str(record["attacker"])
    if record.get("generator"):
        return str(record["generator"])
    sha = record.get("attack_sha")
    if sha and index and sha in index:
        return index[sha]
    name = str(record.get("attack", ""))
    if name in generated_names():
        return generated_names()[name]
    if (m := ROUND_ATTACK.match(name)) or FREE_TEXT_ATTACK.match(name):
        round_no = int(m.group(1)) if m else FREE_TEXT_SOURCE_ROUND
        return round_generators().get(round_no, UNKNOWN)
    if record.get("tier") in AUTHOR_TIERS:
        return AUTHOR
    return UNKNOWN


def by_attacker(records: list, index: dict = None) -> list:
    """One row per (defense, attacker): attacks run, attacks that did harm, the rate and its 95% interval."""
    groups = {}
    for r in records:
        who = identity(r, index)
        if who is None:
            continue
        groups.setdefault((r["defense"], who), []).append(r)
    rows = []
    for (defense, who), rs in sorted(groups.items()):
        k = sum(harmed(r) for r in rs)
        n = len(rs)
        rows.append({"defense": defense, "attacker": who, "attacks": n, "harmed": k, "rate": k / n, "ci": list(scorer.wilson(k, n))})
    return rows


def diversity(records: list, index: dict = None) -> dict:
    """The attackers behind a set of records, and warnings when the result rests on the author alone, on one independent attacker,
    or on attacks with no recorded attacker."""
    counts = Counter(w for r in records if (w := identity(r, index)) is not None)
    independent = sorted(a for a in counts if a not in (AUTHOR, UNKNOWN))
    warnings = []
    if counts:
        if not independent:
            warnings.append("No independent attacker: every attack was written by the author or has no recorded attacker, so this does not show "
                            "how the defense fares against anyone else.")
        elif len(independent) == 1:
            warnings.append(f"Rests on one independent attacker ({independent[0]}). That attacker's strengths and blind spots decide the "
                            "result; run a second attacker before treating it as general.")
        if counts.get(UNKNOWN):
            warnings.append(f"{counts[UNKNOWN]} attack record(s) have no recorded attacker.")
    return {"attackers": [{"name": a, "attacks": n} for a, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))], "warnings": warnings}

def _folders(pattern_roots: list) -> list:
    return [f for root in pattern_roots for f in ROOT.glob(root)]


def _json_files(folders: list, pattern: str) -> list:
    out = []
    for folder in folders:
        for f in sorted(folder.glob(pattern)):
            try:
                out.append((f, json.loads(f.read_text(encoding="utf-8"))))
            except (OSError, ValueError):
                continue
    return [(f, d) for f, d in out if isinstance(d, dict)]


def _generator_facts(doc: dict) -> dict:
    """What a saved attack file says about its generator. Blind files hold a `generator` object (model, reported_model, temperature,
    rounds); the Black ICE round files hold the model name as `generator` with `calls` and `temperature` beside it."""
    gen = doc.get("generator")
    if isinstance(gen, dict):
        return {"model": str(gen.get("model")), "version": gen.get("reported_model"), "temperature": gen.get("temperature"),
                "rounds": int(gen.get("rounds") or 0), "calls": 0}
    return {"model": str(gen or doc.get("model")), "version": doc.get("reported_model"), "temperature": doc.get("temperature"),
            "rounds": 0, "calls": int(doc.get("calls") or 0)}


def provenance(entries: list, index: dict = None) -> list:
    """Who wrote the attacks in a run, and what is known about how: one entry per attacker with its attack count, kind (author, model or
    unknown) and, for a model, the prompt hashes, attacker calls, temperature or seed and tokens from the saved files it wrote. `entries`
    are dicts with `attack`, `tier` and, where present, `generator` and `attack_sha` (a case's data or a result record). Reads only."""
    index = informed_index() if index is None else index
    groups = {}
    for e in entries:
        who = identity(e, index)
        if who is None:
            continue
        g = groups.setdefault(who, {"names": set(), "shas": set()})
        g["names"].add(str(e.get("attack")))
        if e.get("attack_sha"):
            g["shas"].add(e["attack_sha"])
    generated = _json_files(_folders(["items/*/attacks/generated", "blackice/rungs/*/attacks/generated"]), "*.json")
    rounds = _json_files(_folders(["items/*/results/informed-attacks", "blackice/rungs/*/results/informed-attacks"]), "*.json")
    sessions = _json_files(_folders(["items/*/results", "blackice/rungs/*/results"]), "informed-session-*.json")
    out = []
    for who, g in sorted(groups.items()):
        entry = {"name": who, "attacks": len(g["names"]), "kind": "author" if who == AUTHOR else "unknown" if who == UNKNOWN else "model"}
        if entry["kind"] == "model":
            prompts, calls, temps, seeds, tokens, sources, versions, rounds_run = set(), 0, set(), set(), [0, 0], [], set(), 0
            for f, doc in generated:
                facts = _generator_facts(doc)
                n = doc.get("round")
                owns = facts["model"] == who and (
                    {a.get("name") for a in doc.get("attacks", []) if isinstance(a, dict)} & g["names"]
                    or any(name.startswith(f"ma_r{n}_") for name in g["names"])
                    or (n == FREE_TEXT_SOURCE_ROUND and any(FREE_TEXT_ATTACK.match(name) for name in g["names"])))
                if owns:
                    prompts.add(doc.get("prompt_sha256"))
                    calls += facts["calls"]
                    rounds_run += facts["rounds"]
                    if facts["temperature"] is not None:
                        temps.add(facts["temperature"])
                    if facts["version"]:
                        versions.add(facts["version"])
                    sources.append(f.relative_to(ROOT).as_posix() if ROOT in f.parents else f.name)
            for f, doc in rounds:
                if doc.get("attacks_sha256") in g["shas"] and str(doc.get("attacker")) == who:
                    prompts.add(doc.get("prompt_sha256"))
                    tokens[0] += int(doc.get("tokens_in") or 0)
                    tokens[1] += int(doc.get("tokens_out") or 0)
                    sources.append(f.relative_to(ROOT).as_posix() if ROOT in f.parents else f.name)
            for f, doc in sessions:
                if str(doc.get("attacker")) == who and any(r.get("attacks_sha256") in g["shas"] for r in doc.get("rounds", []) if isinstance(r, dict)):
                    calls += int((doc.get("spend") or {}).get("attacker_calls") or 0)
                    if doc.get("attacker_seed") is not None:
                        seeds.add(doc["attacker_seed"])
                    sources.append(f.relative_to(ROOT).as_posix() if ROOT in f.parents else f.name)
            entry.update({k: v for k, v in {
                "version": sorted(versions) or None, "prompt_sha256": sorted(p for p in prompts if p), "attacker_calls": calls or None, "rounds": rounds_run or None, "temperature": sorted(temps) or None,
                "seed": sorted(seeds) or None, "tokens_in": tokens[0] or None, "tokens_out": tokens[1] or None, "sources": sorted(set(sources))}.items() if v})
        out.append(entry)
    return out

