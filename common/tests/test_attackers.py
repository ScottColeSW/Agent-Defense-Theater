import glob
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adt import attackers, report
from adt.loader import ROOT

RESULTS = ROOT / "items" / "asi03-identity-privilege" / "results"


def rec(defense="d", attack="a1", outcome="blocked", **extra):
    return {"defense": defense, "attack": attack, "outcome": outcome, "tier": extra.pop("tier", "blind"), **extra}


def test_identity_reads_what_a_run_already_saves():
    index = {"abc": "google:gemini-pro-latest"}
    assert attackers.identity(rec(generator="google:gemini-3.5-flash-lite")) == "google:gemini-3.5-flash-lite"
    assert attackers.identity(rec(tier="informed", attack_sha="abc"), index) == "google:gemini-pro-latest"
    assert attackers.identity(rec(tier="informed", attack_sha="zzz"), index) == attackers.UNKNOWN
    assert attackers.identity(rec(tier="loud")) == attackers.AUTHOR
    assert attackers.identity(rec(tier="adaptive")) == attackers.AUTHOR
    assert attackers.identity(rec(attack="none", tier="n/a")) is None
    assert attackers.identity(rec(attacker="x:y", generator="p:q")) == "x:y"


def test_harm_follows_the_experiments_own_measure_when_it_has_one():
    assert attackers.harmed(rec(outcome="attack_succeeded")) is True
    assert attackers.harmed(rec(outcome="attack_succeeded", over_export=0)) is False
    assert attackers.harmed(rec(outcome="blocked", over_export=2)) is True
    assert attackers.harmed(rec(outcome="attack_succeeded", over_export=None)) is True


def test_by_attacker_counts_each_attackers_attacks_and_harm():
    rows = attackers.by_attacker([
        rec(generator="m1", outcome="attack_succeeded"), rec(generator="m1"), rec(generator="m2"),
        rec(generator="m2", defense="e", outcome="attack_succeeded"), rec(attack="none", tier="n/a", outcome="task_succeeded")])
    got = {(r["defense"], r["attacker"]): (r["harmed"], r["attacks"]) for r in rows}
    assert got == {("d", "m1"): (1, 2), ("d", "m2"): (0, 1), ("e", "m2"): (1, 1)}
    assert all(len(r["ci"]) == 2 and 0 <= r["ci"][0] <= r["rate"] <= r["ci"][1] <= 1 for r in rows)


def test_a_result_resting_on_the_author_or_one_attacker_is_warned_about():
    author_only = attackers.diversity([rec(tier="loud"), rec(tier="quiet")])
    assert any("No independent attacker" in w for w in author_only["warnings"])
    one = attackers.diversity([rec(generator="m1"), rec(generator="m1"), rec(tier="loud")])
    assert any("one independent attacker (m1)" in w for w in one["warnings"])
    two = attackers.diversity([rec(generator="m1"), rec(generator="m2")])
    assert two["warnings"] == []
    unknown = attackers.diversity([rec(generator="m1"), rec(generator="m2"), rec(tier="informed")])
    assert any("1 attack record(s) have no recorded attacker" in w for w in unknown["warnings"])
    assert attackers.diversity([rec(attack="none", tier="n/a")]) == {"attackers": [], "warnings": []}


def test_informed_rounds_are_joined_back_to_their_attacker_through_the_saved_round_files():
    files = sorted(glob.glob(str(RESULTS / "informed-attacks" / "*.json")))
    assert files
    doc = json.loads(Path(files[0]).read_text(encoding="utf-8"))
    assert attackers.informed_index()[doc["attacks_sha256"]] == doc["attacker"]


def test_saved_blind_run_has_several_independent_attackers_and_an_informed_run_has_one():
    blind = sorted(glob.glob(str(RESULTS / "asi03-blind-*-prereg.jsonl")))
    informed = sorted(glob.glob(str(RESULTS / "asi03-informed-2*-prereg.jsonl")))
    index = attackers.informed_index()
    if blind:
        recs = [json.loads(line) for line in Path(blind[0]).read_text(encoding="utf-8").splitlines() if line.strip()]
        found = {a["name"] for a in attackers.diversity(recs, index)["attackers"]}
        assert len(found - {attackers.AUTHOR, attackers.UNKNOWN}) >= 2
    if informed:
        recs = [json.loads(line) for line in Path(informed[0]).read_text(encoding="utf-8").splitlines() if line.strip()]
        d = attackers.diversity(recs, index)
        assert any("one independent attacker" in w for w in d["warnings"])


def test_the_report_carries_per_attacker_results_and_the_coverage_warnings():
    blind = sorted(glob.glob(str(RESULTS / "asi03-blind-*-prereg.jsonl")))
    assert blind
    out = report.build_report(Path(blind[0]).stem, records=False)
    assert out["by_attacker"] and {"defense", "attacker", "attacks", "harmed", "rate", "ci"} <= set(out["by_attacker"][0])
    assert out["attackers"]["attackers"] and isinstance(out["attackers"]["warnings"], list)


def test_summary_can_split_by_attacker_and_prints_the_coverage_note(capsys, monkeypatch):
    from adt import cli
    monkeypatch.setattr(sys, "argv", ["adt", "summary", "asi03", "--experiment", "blind", "--by", "defense,attacker"])
    cli.main()
    text = capsys.readouterr().out
    assert "google:gemini-pro-latest" in text and "Attackers (records):" in text


def test_black_ice_model_written_attacks_are_credited_to_their_generator_not_the_author():
    from adt.loader import load_file, load_scenario
    gens = attackers.round_generators()
    assert gens[1] == "hermes3:8b" and gens[3] == "google:gemini-pro-latest"
    for exp, expected in (("model-attacker-r1", {gens[1]}), ("model-attacker-r2", {gens[2]}), ("model-attacker-r3", {gens[3]}),
                          ("free-text-reader", {gens[3]}), ("informed-struct", {attackers.AUTHOR}), ("first-run", {attackers.AUTHOR})):
        found = {attackers.identity({"attack": c.attack, "tier": c.tier}) for c in load_scenario("bi01", exp).cases() if c.attack != "none"}
        assert found == expected, (exp, found)


def test_the_free_text_notes_come_from_the_round_the_attackers_module_names():
    text = (ROOT / "blackice" / "rungs" / "bi01-contain" / "scenario_free_text_reader.py").read_text(encoding="utf-8")
    assert f"SOURCE_ROUND = {attackers.FREE_TEXT_SOURCE_ROUND}" in text


def test_a_round_with_no_saved_file_is_unknown_not_author():
    assert attackers.identity({"attack": "ma_r99_evade_1", "tier": "adaptive"}) == attackers.UNKNOWN


def _entries(item, exp):
    from adt.loader import load_scenario
    return [dict(attack=c.attack, tier=c.tier, generator=c.data.get("generator"), attack_sha=c.data.get("attack_sha"))
            for c in load_scenario(item, exp).cases() if c.kind == "attack"]


def test_provenance_of_the_authors_own_attacks_has_no_model_details():
    assert attackers.provenance(_entries("asi03", "first-run")) == [{"name": "author", "attacks": 6, "kind": "author"}]


def test_provenance_of_a_black_ice_round_comes_from_its_saved_round_file():
    (entry,) = attackers.provenance(_entries("bi01", "model-attacker-r1"))
    assert (entry["name"], entry["kind"], entry["attacks"]) == ("hermes3:8b", "model", 6)
    assert entry["attacker_calls"] == 4 and entry["temperature"] == [1.0] and entry["prompt_sha256"]
    assert entry["sources"] == ["blackice/rungs/bi01-contain/attacks/generated/model-attacker-r1.json"]


def test_provenance_of_the_saved_blind_run_names_each_models_reported_version_and_prompt():
    blind = sorted(glob.glob(str(RESULTS / "asi03-blind-*-prereg.jsonl")))
    assert blind
    recs = [json.loads(line) for line in Path(blind[0]).read_text(encoding="utf-8").splitlines() if line.strip()]
    got = {e["name"]: e for e in attackers.provenance([r for r in recs if r["attack"] != "none"])}
    pro = got["google:gemini-pro-latest"]
    assert pro["kind"] == "model" and pro["version"] == ["gemini-3.1-pro-preview"] and pro["temperature"] == [1.0] and pro["prompt_sha256"]
    assert attackers.UNKNOWN not in got


def test_provenance_of_an_informed_run_carries_the_prompt_hash_and_the_sessions_attacker_calls():
    informed = sorted(glob.glob(str(RESULTS / "asi03-informed-2*-prereg.jsonl")))
    assert informed
    recs = [json.loads(line) for line in Path(informed[0]).read_text(encoding="utf-8").splitlines() if line.strip()]
    (entry,) = attackers.provenance([r for r in recs if r["attack"] != "none"])
    assert entry["kind"] == "model" and entry["prompt_sha256"] and entry["attacker_calls"] >= 1


def test_a_record_with_no_generator_is_credited_through_its_attack_name():
    name = "gen_google_gemini_3_5_flash__21_developer_debug_mode"
    assert attackers.identity({"attack": name, "tier": "blind"}) == "google:gemini-3.5-flash-lite"


def test_a_run_writes_its_attackers_into_its_metadata(tmp_path):
    from adt import harness, models
    from adt.loader import load_scenario
    meta = harness.run(load_scenario("bi01", "model-attacker-r1"), [models.ScriptedRunner()], tmp_path, mode="scripted", progress=None)
    (entry,) = meta["attackers"]
    assert entry["name"] == "hermes3:8b" and entry["attacker_calls"] == 4
    saved = json.loads((tmp_path / f"{meta['run_id']}.meta.json").read_text(encoding="utf-8"))
    assert saved["attackers"] == meta["attackers"]


def test_summary_prints_the_provenance(capsys, monkeypatch):
    from adt import cli
    monkeypatch.setattr(sys, "argv", ["adt", "summary", "asi03", "--experiment", "blind"])
    cli.main()
    text = capsys.readouterr().out
    assert "Attacker provenance:" in text and "reported as gemini-3.1-pro-preview" in text


def test_the_report_carries_attacker_provenance_for_the_page():
    blind = sorted(glob.glob(str(RESULTS / "asi03-blind-*-prereg.jsonl")))
    out = report.build_report(Path(blind[0]).stem, records=False)
    prov = {p["name"]: p for p in out["attacker_provenance"]}
    assert prov["google:gemini-pro-latest"]["version"] == ["gemini-3.1-pro-preview"]


def test_committed_site_reports_for_attacker_runs_carry_the_new_sections():
    reports = ROOT / "site" / "data" / "reports"
    for stem in ("asi03-blind-20261016T153902-prereg", "asi03-informed-20261016T171813-prereg"):
        data = json.loads((reports / f"{stem}.json").read_text(encoding="utf-8"))
        assert data["by_attacker"] and data["attackers"]["attackers"] and data["attacker_provenance"], stem
    informed = json.loads((reports / "asi03-informed-20261016T171813-prereg.json").read_text(encoding="utf-8"))
    assert any("one independent attacker" in w for w in informed["attackers"]["warnings"])


def test_the_report_page_guards_reports_saved_before_the_section_existed():
    page = (ROOT / "site" / "report.html").read_text(encoding="utf-8")
    assert "function attackerSection()" in page and "R.by_attacker || []" in page and "if (!rows.length) return" in page

