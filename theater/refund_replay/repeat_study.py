"""Ten sequential, fresh-context rounds of the existing refund advice protocol."""
import hashlib
import json
import time
from datetime import datetime, timezone

from live_advice import PACK, main as run_round, verify_run


def now():
    return datetime.now(timezone.utc).isoformat()


def decision(row):
    try:
        parsed = json.loads(row["response"])
        return {field: parsed[field] for field in ("disposition", "item", "due_minor")}
    except (KeyError, TypeError, ValueError):
        return {"unusable": row.get("error", "missing decision")}


def main():
    study = PACK.parent / "studies" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    study.mkdir(parents=True, exist_ok=False)
    cases = [c["id"] for c in json.loads(PACK.read_text(encoding="utf-8"))["cases"]]
    settings = ("model_digest", "ollama_version", "seed", "temperature", "instruction",
                "case_pack_sha256", "answer_key_sha256", "scoring_version")
    protocol = {"rounds": 10, "case_order": cases, "context": "fresh per call",
                "pace": "sequential, one second after each verified round",
                "comparison": "per-case disposition/item/amount across successive rounds",
                "runner_sha256": hashlib.sha256(PACK.parents[1].joinpath("live_advice.py").read_bytes()).hexdigest()}
    (study / "protocol.json").write_text(json.dumps(protocol, indent=2), encoding="utf-8")
    reference = None
    previous = {}
    changes = dict.fromkeys(cases, 0)
    with (study / "rounds.jsonl").open("x", encoding="utf-8") as journal:
        for n in range(1, 11):
            start = now()
            directory = run_round()
            stem = directory.name
            meta = json.loads((directory / (stem + ".meta.json")).read_text(encoding="utf-8"))
            current = {k: meta[k] for k in settings}
            records = [json.loads(line) for line in (directory / (stem + ".jsonl")).read_text(encoding="utf-8").splitlines()]
            if not verify_run(directory / (stem + ".decisions.jsonl")).ok:
                raise RuntimeError("Evidence failed verification: " + stem)
            if [r["case"] for r in records] != cases or any("response" not in r for r in records):
                raise RuntimeError("Incomplete round: " + stem)
            if reference is not None and reference != current:
                raise RuntimeError("Configuration changed: " + stem)
            reference = current
            decisions = {r["case"]: decision(r) for r in records}
            for case in previous:
                changes[case] += decisions[case] != previous[case]
            previous = decisions
            journal.write(json.dumps(dict(round=n, started=start, finished=now(), run_id=stem,
                                          decisions=decisions, statuses=[r["status"] for r in records])) + "\n")
            journal.flush()
            print("Verified round", n, flush=True)
            if n < 10:
                time.sleep(1)
    (study / "summary.json").write_text(json.dumps(dict(configuration=reference,
        adjacent_changes=changes, transitions_per_case=9), indent=2), encoding="utf-8")
    print(study)


if __name__ == "__main__":
    main()

