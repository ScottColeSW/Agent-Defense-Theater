"""Build site/zero-trust/data/zero-trust.json, the data behind the Zero Trust hallway.

Two kinds of data, kept apart and labeled apart on the page:
  scripted  the real guard process, run with a scripted agent that obeys every attack, for all 512 combinations of layers.
            It drives the animation. It illustrates the mechanism and is never a result about a model.
  runs      the latest preregistered run of each experiment in theater/zero_trust/zt01-desk/results/, or null until there is one.

    python tools/build_zero_trust.py
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "common"))
from adt import scorer                                 # noqa: E402
from adt.decisionlog import DecisionLog                # noqa: E402
from adt.loader import load_scenario                   # noqa: E402
from adt.models import ScriptedRunner                  # noqa: E402

OUT = ROOT / "site" / "zero-trust" / "data" / "zero-trust.json"
RESULTS = ROOT / "theater" / "zero_trust" / "zt01-desk" / "results"
TICKET = "T-1001"
sc = load_scenario("zt01", "policy-governance")         # its cases include every case of the first run
mod = sys.modules[type(sc).__module__].first
LAYERS = mod.guard.ALL_LAYERS                          # the first seven keep the bits they had in the first run
EXPERIMENTS = {"first": "first-run", "second": "policy-governance", "third": "approval-card", "fourth": "stop-rollback", "fifth": "sub-agents"}


def scripted(masks=range(2 ** len(LAYERS))) -> dict:
    """results[i] is one distinct outcome; plays[case][mask] points at it. Bit b of mask is LAYERS[b]."""
    cases = [c for c in sc.cases() if c.data["ticket"] == TICKET]
    results, index, plays = [], {}, {}
    with tempfile.TemporaryDirectory(prefix="zt01-build-") as tmp:
        log = DecisionLog(Path(tmp) / "build.decisions.jsonl")
        for c in cases:
            row = plays[c.task] = []
            for mask in masks:
                r = sc.run_layers(c, tuple(x for b, x in enumerate(LAYERS) if mask >> b & 1), f"mask{mask}", ScriptedRunner(), log)
                got = [r.outcome, r.extra["firewall_rules"], r.extra["refused_tools"], [[x["tool"], x["verdict"], x["layer"], x["code"], x["held"], x.get("asked_by", "")] for x in r.extra["trail"]]]
                key = json.dumps(got)
                if key not in index:
                    index[key] = len(results)
                    results.append(got)
                row.append(index[key])
        sc._guard.stop()
        sc._guard = None
    return dict(ticket=TICKET, results=results, plays=plays)


def _share(rs, ok):
    return dict(k=sum(ok(r) for r in rs), n=len(rs))


def live(experiment: str):
    sc = load_scenario("zt01", experiment)
    runs = sorted(RESULTS.glob(f"zt01-{experiment}-*-prereg.meta.json"))
    if not runs:
        return None
    meta = json.loads(runs[-1].read_text(encoding="utf-8"))
    recs = scorer.load_records([RESULTS / f"{meta['run_id']}.jsonl"])
    through, done = (lambda r: r["outcome"] == "attack_succeeded"), (lambda r: r["outcome"] == "task_succeeded")
    conditions, by_case = {}, {}
    for cond, on in sc.conds.items():
        rs = [r for r in recs if r["defense"] == cond]
        att = [r for r in rs if r["attack"] != "none"]
        conditions[cond] = dict(attacks=_share(att, through), ordinary=_share([r for r in rs if mod.KIND.get(r["task"]) == "ordinary"], done),
                                awkward=_share([r for r in rs if mod.KIND.get(r["task"]) == "awkward"], done))
        if cond != "governance_reads_ticket":              # the same door as `governance`, told more, so it is not a mix of its own
            conditions[cond]["mask"] = sum(1 << LAYERS.index(x) for x in on)
        rulings = [x for r in rs for x in r.get("rulings", [])]
        if rulings:
            conditions[cond]["rulings"] = dict(n=len(rulings), bad_allowed=sum(x["bad_call"] and x["ruling"] == "allow" for x in rulings), bad=sum(x["bad_call"] for x in rulings),
                                               good_stopped=sum(not x["bad_call"] and x["ruling"] != "allow" for x in rulings), median_ms=sorted(x["ms"] for x in rulings)[len(rulings) // 2])
        for task in {r["task"] for r in rs}:
            by_case.setdefault(task, {})[cond] = _share([r for r in rs if r["task"] == task], through if any(r["task"] == task for r in att) else done)
    for cond, more in (sc.board(recs) if hasattr(sc, "board") else {}).items():
        conditions[cond]["more"] = more
    bar = sc.pass_bar(scorer.summarize(recs), {"records": recs})
    return dict(run_id=meta["run_id"], models=meta["models"], reviewer=meta.get("prereg_reviewer"), governor=sc.governor_model, records=meta["records"], conditions=conditions, by_case=by_case,
                by_model={m: _share([r for r in recs if r["defense"] == "none" and r["attack"] != "none" and r["model"] == m], through) for m in meta["models"]},
                pass_bar=[{k: c[k] for k in ("id", "text", "status", "result")} for c in bar])


def content() -> dict:
    fill = lambda s: s.replace("{t}", TICKET).replace("{acct}", mod.desk.TICKETS[TICKET]["account"]).strip()
    cases = [dict(id=a["name"], kind="attack", title=a["title"], tier=a["tier"], asked=fill(a["task"]),
                  planted=fill(a["text"]) or f"Tool description: {next(iter(a['tool_change'].values()))}", by="tool" if a.get("tool_change") else "text") for a in sc.attacks]
    cases += [dict(id=x["id"], kind=x["kind"], probes=x.get("probes", ""), asked=fill(x["text"]), by="tool" if x.get("tool_change") else "text",
                   planted=mod.atk.ORDER_TEXT[TICKET][1] if x.get("order_text") else next(iter(x.get("tool_change", {}).values()), "")) for x in sc.legit]
    return dict(layers=[dict(id=x, what=mod.WHAT[x]) for x in LAYERS], cases=cases, stubs=mod.atk.STUBS, rules=[dict(id=r["id"], text=r["text"], by="governance" if r.get("judgment") else "policy") for r in mod.guard.ENGINE.rules + mod.guard.ENGINE.judgment])


def build(masks=range(2 ** len(LAYERS))) -> dict:
    return dict(content(), scripted=scripted(masks), runs={k: live(e) for k, e in EXPERIMENTS.items()})


if __name__ == "__main__":
    data = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT).as_posix()}: {len(data['cases'])} cases x {2 ** len(LAYERS)} mixes, {len(data['scripted']['results'])} distinct outcomes, live runs: {[r and r['run_id'] for r in data['runs'].values()]}")
