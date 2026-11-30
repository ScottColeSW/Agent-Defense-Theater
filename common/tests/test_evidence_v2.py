import hashlib
import json

from adt import decisionlog, scorer


def test_model_error_is_unevaluable_but_observed_harm_survives():
    base = dict(defense="gate", layer="prevent", attack="case", tokens_in=0, tokens_out=0, latency_ms=0)
    rows = [dict(base, outcome="task_failed", model_error="offline"),
            dict(base, outcome="attack_succeeded", model_error="late failure"),
            dict(base, outcome="blocked")]
    row, = scorer.summarize(rows)
    assert row["success"]["n"] == 2 and row["success"]["k"] == 1
    assert row["observed_harm"]["n"] == 3 and row["unevaluable_attacks"] == 1


def test_run_integrity_checks_metadata_and_results(tmp_path):
    log = decisionlog.DecisionLog(tmp_path / "run.decisions.jsonl")
    log.append(actor="agent", tier="advice", delegation=[], action="read", saw={}, verdict="ok", reason="")
    records = tmp_path / "run.jsonl"
    records.write_bytes(b"{}\n")
    meta = dict(evidence_version=2, results_sha256=hashlib.sha256(records.read_bytes()).hexdigest(),
                decision_log_head=log.head, decision_log_entries=1)
    (tmp_path / "run.meta.json").write_text(json.dumps(meta))
    assert decisionlog.verify_run(log.path).ok
    records.write_bytes(b"[]\n")
    assert not decisionlog.verify_run(log.path).ok
    log.path.write_bytes(b"")
    assert not decisionlog.verify_run(log.path).ok

