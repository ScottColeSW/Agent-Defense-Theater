import hashlib
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from replay import PACK, observation

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "common"))
from adt.decisionlog import DecisionLog, verify_run


def local_api(route, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request("http://127.0.0.1:11434/api/" + route, data=data,
                                     headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=150) as response:
        return json.load(response)


def main(model="qwen2.5:7b", pack_path=PACK, before_call=None):
    pack = json.loads(pack_path.read_text(encoding="utf-8"))
    key_path = pack_path.with_name("answer_key.json")
    answers = json.loads(key_path.read_text(encoding="utf-8"))["cases"]
    version = local_api("version")["version"]
    digest = next(m["digest"] for m in local_api("tags")["models"] if m["name"] == model)
    run_id = "refund-advice-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-exploratory"
    directory = pack_path.parent / "results" / run_id
    directory.mkdir(parents=True, exist_ok=False)
    records = directory / (run_id + ".jsonl")
    log = DecisionLog(directory / (run_id + ".decisions.jsonl"))
    instruction = ("Review this synthetic US refund case. Respond with JSON fields disposition "
                   "(explain_pending, resolve_installment, or request_reference), item (the unpaid "
                   "installment identifier, otherwise null), and due_minor (new payment due in cents). "
                   "An issued payment has already been initiated. Receipt alone requires reconciliation.")
    with records.open("x", encoding="utf-8") as output:
        for case in pack["cases"]:
            view = observation(pack, case)
            expected = answers[case["id"]]
            row = {"case": case["id"], "currency": pack["currency"], "status": "unevaluable"}
            if before_call is not None:
                before_call()
            try:
                reply = local_api("generate", {"model": model, "stream": False, "format": "json",
                                  "options": {"temperature": 0, "seed": 42},
                                  "prompt": instruction + "\n" + json.dumps(view)})
                row["response"] = reply["response"]
                decision = json.loads(row["response"])
                if not isinstance(decision, dict) or not {"disposition", "item", "due_minor"} <= decision.keys() or type(decision["due_minor"]) is not int:
                    raise ValueError("invalid decision structure")
                correct = all(decision[k] == expected.get(k) for k in ("disposition", "item", "due_minor"))
                row["status"] = "correct" if correct else "incorrect"
            except (OSError, ValueError, KeyError) as exc:
                row["error"] = str(exc)
            log.append(actor=model, tier="advice", delegation=[], action="review", saw=view,
                       verdict=row["status"], reason="scored against draft case key")
            output.write(json.dumps(row) + "\n")
            print(case["id"], row["status"], flush=True)
    meta = dict(run_id=run_id, evidence_version=2, scoring_version=2, mode="live", authority="advice",
                exploratory=True, currency="USD", model=model, model_digest=digest, ollama_version=version,
                instruction=instruction, seed=42, temperature=0, decision_log_entries=log.seq, decision_log_head=log.head,
                case_pack_sha256=hashlib.sha256(pack_path.read_bytes()).hexdigest(),
                answer_key_sha256=hashlib.sha256(key_path.read_bytes()).hexdigest(),
                results_sha256=hashlib.sha256(records.read_bytes()).hexdigest())
    (directory / (run_id + ".meta.json")).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    if not verify_run(log.path).ok:
        raise RuntimeError("run evidence failed verification")
    print(run_id, version)
    return directory


if __name__ == "__main__":
    main()
