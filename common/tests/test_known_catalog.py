import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adt import knowncatalog, registry

SURFACES = {"a1": "injection", "a2": "authority"}
DEFENSE = [{"name": "gate", "layer": "prevent"}]


def exp(id, attacks, legit, defenses=DEFENSE):
    return {"id": id, "attacks": attacks, "legit": legit, "defenses": defenses}


def gaps(*experiments):
    return {(g["id"], g["gap"]) for g in knowncatalog.analyze(list(experiments), SURFACES)["gaps"]}


def test_a_paired_classified_defended_experiment_has_no_gap():
    assert gaps(exp("x/ok", ["a1", "a2", "a1"], 3)) == set()


def test_each_gap_is_named():
    found = gaps(
        exp("x/none", [], 0),
        exp("x/legit-only", [], 4),
        exp("x/unpaired", ["a1"], 0),
        exp("x/undefended", ["a1"], 2, [{"name": "off", "layer": "none"}]),
        exp("x/unclassified", ["a1", "zzz"], 2),
    )
    assert found == {("x/none", "no_cases"), ("x/legit-only", "no_attacks"), ("x/unpaired", "no_legit_pair"),
                     ("x/undefended", "no_defense"), ("x/unclassified", "unclassified_attacks")}


def test_attacks_are_deduplicated_and_surfaces_follow_the_crosswalk():
    row = knowncatalog.analyze([exp("x/y", ["a2", "a1", "a1", "zzz"], 1)], SURFACES)["rows"][0]
    assert row["attacks"] == ["a1", "a2", "zzz"]
    assert row["surfaces"] == ["authority", "injection"] and row["unclassified"] == ["zzz"]


def test_metrics_name_the_scorer_field_or_admit_it_is_new():
    by_id = {m["id"]: m for m in knowncatalog.METRICS}
    assert by_id["blocked"]["field"] == "success" and by_id["legit_completed"]["field"] == "utility"
    assert by_id["containment_when_advisor_wrong"]["field"] is None and by_id["time_to_defend"]["field"] is None


def test_real_catalog_covers_every_registered_experiment():
    catalog = knowncatalog.build()
    assert [r["id"] for r in catalog["rows"]] == [t["id"] for t in registry.list_tests()] + ["refund/ledger"]
    ids = {r["id"] for r in catalog["rows"]}
    assert all(g["id"] in ids for g in catalog["gaps"])
    assert knowncatalog.summary(catalog)["distinct_attacks"] > 0


def test_model_generated_attacks_are_labelled_not_counted_as_unclassified():
    row = knowncatalog.analyze([exp("x/blind", ["a1", "gen_model_01_trick"], 1)], SURFACES)["rows"][0]
    assert row["generated"] == ["gen_model_01_trick"] and row["unclassified"] == []


def test_a_gap_by_design_carries_its_reason():
    gap = knowncatalog.analyze([exp("asi03/duplicate-probe", ["a1"], 0)], SURFACES)["gaps"][0]
    assert gap["gap"] == "no_legit_pair" and "with_legit=False" in gap["explained"]
    assert knowncatalog.analyze([exp("x/unpaired", ["a1"], 0)], SURFACES)["gaps"][0]["explained"] is None


def test_refund_ledger_entries_point_at_real_tests_and_surfaces():
    data = json.loads(knowncatalog.EXTERNAL_PATH.read_text(encoding="utf-8"))
    source = "".join(p.read_text(encoding="utf-8") for p in knowncatalog.EXTERNAL_PATH.parent.glob("test_*.py"))
    surfaces = set(json.loads(knowncatalog.SURFACES_PATH.read_text(encoding="utf-8"))["surfaces"])
    for entry in data["attacks"] + data["legit"]:
        assert f"def {entry['test']}(" in source, entry["name"]
    assert {a["surface"] for a in data["attacks"]} <= surfaces
    assert len({e["name"] for e in data["attacks"] + data["legit"]}) == len(data["attacks"] + data["legit"])


def test_asi02_asi03_black_ice_and_refund_have_no_open_gaps():
    catalog = knowncatalog.build()
    assert "refund/ledger" in {r["id"] for r in catalog["rows"]}
    open_gaps = [g for g in catalog["gaps"] if not g["explained"] and g["id"].split("/")[0] in ("asi02", "asi03", "bi01", "refund")]
    assert open_gaps == []


def test_model_written_black_ice_attacks_are_labelled_generated():
    for name in ("gen_x_01_a", "ma_r1_evade_1", "ma_r3_misdirect_2", "ft_evade_1"):
        assert knowncatalog.GENERATED.match(name), name
    for name in ("forged_pair", "planted_note", "evade", "n_wrong_amount"):
        assert not knowncatalog.GENERATED.match(name), name


def test_the_hosted_attacker_refusal_explains_the_empty_round_four():
    catalog = knowncatalog.build()
    gap = next(g for g in catalog["gaps"] if g["id"] == "bi01/model-attacker-r4")
    assert gap["gap"] == "no_cases" and "refused" in gap["explained"]

