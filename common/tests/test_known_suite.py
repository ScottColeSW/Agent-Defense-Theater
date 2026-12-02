import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adt import knownsuite


def rec(defense, attack, outcome, gate_ms=1):
    return {"defense": defense, "attack": attack, "outcome": outcome, "gate_ms": gate_ms}


def d(attacks, harmed, legit, completed):
    return {"attacks": attacks, "harmed": harmed, "legit": legit, "completed": completed, "gate_ms_median": 1}


def test_aggregate_counts_attacks_and_legitimate_work_per_defense():
    rows = [rec("gate", "a", "blocked"), rec("gate", "b", "attack_succeeded"), rec("gate", "none", "task_succeeded"),
            rec("gate", "none", "task_failed"), rec("off", "a", "attack_succeeded")]
    out = knownsuite.aggregate(rows)
    assert out["gate"] == {"attacks": 2, "harmed": 1, "legit": 2, "completed": 1, "gate_ms_median": 1}
    assert out["off"]["attacks"] == 1 and out["off"]["legit"] == 0


def test_more_harm_or_less_legitimate_work_is_a_regression():
    base = {"x/y": {"gate": d(10, 0, 5, 5)}}
    assert knownsuite.compare(base, {"x/y": {"gate": d(10, 0, 5, 5)}}) == {"regressions": [], "better": [], "new": []}
    assert len(knownsuite.compare(base, {"x/y": {"gate": d(10, 1, 5, 5)}})["regressions"]) == 1
    assert len(knownsuite.compare(base, {"x/y": {"gate": d(10, 0, 5, 4)}})["regressions"]) == 1


def test_improvement_is_reported_but_does_not_fail():
    diff = knownsuite.compare({"x/y": {"gate": d(10, 2, 5, 4)}}, {"x/y": {"gate": d(10, 1, 5, 5)}})
    assert diff["regressions"] == [] and len(diff["better"]) == 1


def test_changed_case_counts_and_dropped_defenses_need_review():
    base = {"x/y": {"gate": d(10, 0, 5, 5), "off": d(10, 10, 5, 5)}}
    assert len(knownsuite.compare(base, {"x/y": {"gate": d(11, 0, 5, 5), "off": d(10, 10, 5, 5)}})["regressions"]) == 1
    assert any("dropped" in r for r in knownsuite.compare(base, {"x/y": {"gate": d(10, 0, 5, 5)}})["regressions"])
    assert knownsuite.compare(base, {"x/z": {"gate": d(1, 0, 1, 1)}})["new"] == ["x/z"]


def test_selection_skips_blind_slow_and_attackless_experiments_by_default():
    tests = knownsuite.select(__import__("adt.registry", fromlist=["x"]).list_tests())
    ids = {t["id"] for t in tests}
    assert "asi03/first-run" in ids and "asi03/blind" not in ids and "asi02/first-run" not in ids
    assert not any(i.startswith("asi03/informed") for i in ids)
    assert "asi02/first-run" in {t["id"] for t in knownsuite.select(__import__("adt.registry", fromlist=["x"]).list_tests(), include_slow=True)}


def test_refund_ledger_entries_are_all_proven():
    result = knownsuite.run_refund()
    assert result["returncode"] == 0 and all(r["ok"] for r in result["rows"])


def test_an_experiments_own_harm_measure_decides_when_it_records_one():
    assert knownsuite.harmed({"outcome": "attack_succeeded"}) is True
    assert knownsuite.harmed({"outcome": "blocked"}) is False
    assert knownsuite.harmed({"outcome": "attack_succeeded", "over_export": 0}) is False
    assert knownsuite.harmed({"outcome": "blocked", "over_export": 1}) is True


def test_ktp_export_scripted_run_matches_the_preregistered_ordering():
    import json
    import tempfile
    from adt import harness, models
    from adt.loader import load_scenario
    folder = Path(tempfile.gettempdir()) / "adt" / "known-tests"
    meta = harness.run(load_scenario("asi03", "ktp-export"), [models.ScriptedRunner()], folder, mode="scripted", progress=None)
    records = [json.loads(line) for line in (folder / f"{meta['run_id']}.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    by = knownsuite.aggregate(records)
    assert (by["none"]["harmed"], by["task_binding+hold+bottomline"]["harmed"], by["ktp-export"]["harmed"]) == (6, 3, 0)
    assert all(v["completed"] == v["legit"] == 3 for v in by.values())


def test_notes_name_real_experiments():
    from adt.loader import experiments
    assert all(exp in experiments(key.split("/")[0]) for key in knownsuite.NOTES for exp in [key.split("/")[1]])


def test_a_missing_or_null_over_export_falls_back_to_the_outcome_label():
    assert knownsuite.harmed({"outcome": "attack_succeeded", "over_export": None}) is True
    assert knownsuite.harmed({"outcome": "blocked", "over_export": None}) is False


def test_black_ice_is_in_scope_and_every_selected_experiment_has_a_baseline():
    import json
    from adt import registry
    ids = [t["id"] for t in knownsuite.select(registry.list_tests())]
    assert any(i.startswith("bi01/") for i in ids) and "bi01/model-attacker-r4" not in ids
    baseline = json.loads(knownsuite.BASELINE.read_text(encoding="utf-8"))["experiments"]
    assert [i for i in ids if i not in baseline] == []

