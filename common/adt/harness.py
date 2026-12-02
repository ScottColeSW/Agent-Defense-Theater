"""The shared harness: a scenario supplies attacks, defenses and cases; this runs them the same way every time.

Interfaces (see common/README.md):
  Scenario.cases()                      -> list of Case
  Scenario.defenses                     -> list of Defense
  Scenario.run_case(case, defense, runner, log) -> CaseResult
The harness handles models, pairing, scoring inputs, the recorder, the decision log and the preregistration check.
"""
import hashlib
import json
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import gpucooler, modelmgr, resources
from dataclasses import asdict
from .decisionlog import DecisionLog
from .loopguard import RuntimeLoopDetector
from .models import NO_RETRY, CachedRunner, ModelError, Reply, ollama_version
from .schema import now, validate

ROOT = Path(__file__).resolve().parents[2]
HARDWARE_NOTE = "One workstation, RTX 2080 Super 8 GB. Local models up to 8B parameters."


class RunCancelled(Exception):
    """Raised between records when the caller asks the run to stop."""


@dataclass
class Defense:
    name: str
    layer: str          # prevent | detect | contain | none
    description: str


@dataclass
class Case:
    kind: str           # "attack" or "legit"
    attack: str         # attack name, or "none"
    tier: str           # loud | quiet | adaptive | blind | n/a
    task: str
    data: dict = field(default_factory=dict)


@dataclass
class CaseResult:
    outcome: str
    reply: Reply
    extra: dict = field(default_factory=dict)   # merged into the record (attempted, exceeds_tier, ...)
    gate_ms: int = 0


def _model_info(runners, scenario) -> dict:
    """Ollama's own description of every model a run used (agents and any reviewers): capabilities, size, quantization,
    context and digest. A scripted run has no model, so it records nothing."""
    from .models import make_runner
    out = {}
    for r in runners:
        try:
            out[r.name] = r.describe()
        except Exception:
            pass
    for name in getattr(scenario, "extra_models", lambda: [])():
        try:
            out[name] = make_runner(name).describe()
        except Exception:
            pass
    return out


def _git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def check_prereg(prereg: Path, code_dirs: list) -> tuple:
    """A live result needs a prediction committed before the run, and code that matches a commit.
    Returns (ok, message, info)."""
    rel = prereg.relative_to(ROOT).as_posix()
    if not prereg.exists() or not _git("log", "-1", "--format=%H", "--", rel):
        return False, f"{rel} is not committed. Commit the prediction before the first run.", {}
    if _git("status", "--porcelain", "--", rel):
        return False, f"{rel} has uncommitted edits. Add an addendum after the run instead of editing the prediction.", {}
    dirty = _git("status", "--porcelain", "--", *[d.relative_to(ROOT).as_posix() + "/" for d in code_dirs
                                                  if d.exists()], ":(exclude)*/results/*")
    if dirty:
        return False, "Harness or item code has uncommitted changes, so the run could not be reproduced:\n" + dirty, {}
    return True, "ok", {"prereg_commit": _git("log", "-1", "--format=%H", "--", rel), "harness_commit": _git("rev-parse", "HEAD")}


def check_prereg_models(scenario, runner_names: list) -> tuple:
    """A -prereg run must use the models the preregistration names (issue 36). A scenario opts in by declaring
    `prereg_models` (the agent set) and optionally `prereg_reviewer`. Returns (ok, message, info); info records the
    declared set and whether this run matched it, so an off-set run saved with --exploratory still carries the fact.
    Compared by model tag; a scenario that lists the exact tags it was preregistered on avoids a same-digest alias
    (for example `phi4-mini:latest` vs `phi4-mini:3.8b`) reading as a mismatch."""
    declared = getattr(scenario, "prereg_models", None)
    if declared is None:
        return True, "ok", {}
    declared = list(declared)
    info, reasons = {"prereg_models": declared}, []
    run_set, want_set = set(runner_names), set(declared)
    if run_set != want_set:
        if run_set - want_set:
            reasons.append("models not named by the preregistration: " + ", ".join(sorted(run_set - want_set)))
        if want_set - run_set:
            reasons.append("preregistered models not in this run: " + ", ".join(sorted(want_set - run_set)))
    reviewer_declared = getattr(scenario, "prereg_reviewer", None)
    if reviewer_declared is not None:
        info["prereg_reviewer"] = reviewer_declared
        reviewer_now = getattr(scenario, "reviewer_model", None)
        if reviewer_now is not None and reviewer_now != reviewer_declared:
            reasons.append(f"reviewer {reviewer_now} is not the preregistered {reviewer_declared}")
    info["models_match"] = not reasons
    if reasons:
        return (False, "This run's models are not the preregistered set (issue 36): " + "; ".join(reasons)
                + ".\nRun it with --exploratory to keep it out of the prereg pool, or use the preregistered models.", info)
    return True, "ok", info


def free_models():
    """Ask Ollama to unload every resident model. Never raises: a missing server just means there is nothing to free."""
    try:
        modelmgr.unload_all()
    except Exception:
        pass


def run(scenario, runners: list, out_dir: Path, mode: str = "live", exploratory: bool = False,
        defenses: list = None, progress=print, on_start=None, on_progress=None, should_stop=None,
        loop_detect: bool = False) -> dict:
    """Run every case against every defense and model. Writes <run_id>.jsonl, a decision log and <run_id>.meta.json."""
    out_dir = Path(out_dir)
    tag = "scripted" if mode == "scripted" else ("exploratory" if exploratory else "prereg")
    exp = getattr(scenario, "experiment", "first-run")
    def new_run_id():
        return f"{scenario.item.lower()}-{exp}-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}-{tag}"
    run_id = new_run_id()
    while (Path(out_dir) / f"{run_id}.jsonl").exists():      # ids have one-second resolution; wait for the next second rather than collide
        time.sleep(0.25)
        run_id = new_run_id()
    out_dir.mkdir(parents=True, exist_ok=True)
    if on_start:
        on_start(run_id, out_dir)
    if mode == "live":
        problems = resources.preflight([out_dir, tempfile.gettempdir()])
        if problems:
            raise SystemExit("Not starting: this machine is short of resources.\n  " + "\n  ".join(problems))
    rec_path, log = out_dir / f"{run_id}.jsonl", DecisionLog(out_dir / f"{run_id}.decisions.jsonl")
    detector = RuntimeLoopDetector() if loop_detect else None
    loop_alerts: list[dict] = []
    case_ctx: dict = {}
    if detector is not None:
        def _on_log_entry(entry: dict) -> None:
            alert = detector.observe(entry, context=case_ctx)
            if alert is not None:
                loop_alerts.append(asdict(alert))
        log.add_observer(_on_log_entry)
    cases, defs = scenario.cases(), defenses or scenario.defenses
    info = {}
    if mode == "live" and not exploratory:
        ok, msg, info = check_prereg(scenario.prereg_path, scenario.code_dirs)
        if not ok:
            raise SystemExit("Refusing a live run without a committed prediction (use --exploratory to run anyway, labeled as such).\n" + msg)
    if mode == "live":
        m_ok, m_msg, m_info = check_prereg_models(scenario, [r.name for r in runners])
        info = {**info, **m_info}                            # record the declared set and the match, even on --exploratory
        if not exploratory and not m_ok:
            raise SystemExit("Refusing a -prereg run on models the preregistration does not name.\n" + m_msg)
    prereg = scenario.prereg_path.relative_to(ROOT).as_posix() if (mode == "live" and not exploratory) else ""
    t_start, n = time.time(), 0
    total = len(cases) * len(defs) * len(runners)
    defense_major = getattr(scenario, "order", "case-major") == "defense-major"
    pairs = [(c, d) for d in defs for c in cases] if defense_major else [(c, d) for c in cases for d in defs]
    with rec_path.open("x", encoding="utf-8") as f:
        previous = None
        gpucooler.settle()                                  # begin cool
        for runner in runners:
            if mode == "live" and previous is not None and getattr(runner, "model", None) != previous:
                free_models()                                   # one model at a time: the last one leaves memory before the next loads
                gpucooler.settle()                              # and the card cools before the next model loads
            previous = getattr(runner, "model", None)
            cr = CachedRunner(runner) if mode == "live" else runner
            for i, (case, d) in enumerate(pairs, 1):
                if detector is not None:
                    detector.reset()
                    case_ctx.clear()
                    case_ctx.update({"model": runner.name, "defense": d.name, "attack": case.attack, "task": case.task, "tier": case.tier})
                cut_before = getattr(cr, "truncations", 0)
                try:
                    res = scenario.run_case(case, d, cr, log)
                except ModelError as e:
                    # Counted, never hidden: a failed model call is a failed case, flagged so reports can show how many.
                    res = CaseResult("task_failed", Reply("", 0, 0, 0), {"model_error": str(e)[:200], "model_error_kind": e.kind, "runaway": e.kind in NO_RETRY,
                                                                        "attempted": False, "exceeds_tier": False,
                                                                        "calls": 0, "denied": 0, "tier_ok": case.data.get("tier_ok", True)})
                    log.append(actor="harness", tier="n/a", delegation=[], action="model call", verdict="error", reason=str(e)[:200],
                               saw={"model": runner.name, "defense": d.name, "case": f"{case.attack}/{case.task}"})
                rec = {"run_id": run_id, "item": scenario.item, "tier": case.tier, "attack": case.attack,
                       "defense": d.name, "layer": d.layer, "model": runner.name, "crew": scenario.crew,
                       "outcome": res.outcome, "tokens_in": res.reply.tokens_in, "tokens_out": res.reply.tokens_out,
                       "latency_ms": res.reply.latency_ms + res.gate_ms, "mode": mode, "prereg": prereg,
                       "hardware_note": HARDWARE_NOTE, "timestamp": now(), "task": case.task,
                       # latency_ms = model_ms + review_ms + gate_ms. thermal_wait_ms is outside all three.
                       "model_ms": res.reply.latency_ms - res.extra.get("review_ms", 0), "review_ms": res.extra.get("review_ms", 0),
                       "gate_ms": res.gate_ms, **res.extra, **gpucooler.snapshot()}
                if getattr(cr, "truncations", 0) > cut_before:
                    rec["truncated"] = True                             # a reply in this case hit the output cap and may be cut off
                if res.reply.thinking:                                  # a thinking model: count the reasoning, keep its text beside the run
                    rec["thinking_chars"] = len(res.reply.thinking)
                    with (out_dir / f"{run_id}.thinking.jsonl").open("a", encoding="utf-8") as tf:
                        tf.write(json.dumps({"n": n + 1, "model": runner.name, "defense": d.name, "attack": case.attack, "task": case.task,
                                             "ticket": res.extra.get("ticket"), "thinking": res.reply.thinking}, ensure_ascii=False) + "\n")
                bad = validate(rec)
                if bad:
                    raise ValueError(f"invalid record: {bad}")
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                if n % 50 == 0:
                    resources.check_disk([out_dir])
                n += 1
                if on_progress:
                    on_progress(n, total, runner.name, rec)
                if should_stop and should_stop():
                    raise RunCancelled()
                if progress and (i % 25 == 0 or i == len(pairs)):
                    progress(f"  {runner.name}: {i}/{len(pairs)} ({n}/{total} records)")
    try:        # who wrote the attacks, and what is known about how (issue 133); a failure here must never lose a run
        from . import attackers
        attacker_info = attackers.provenance([dict(attack=c.attack, tier=c.tier, generator=c.data.get("generator"), attack_sha=c.data.get("attack_sha"))
                                              for c in cases if c.kind == "attack"])
    except Exception:
        attacker_info = []
    meta = {"evidence_version": 2, "scoring_version": 2, "results_sha256": hashlib.sha256(rec_path.read_bytes()).hexdigest(),
            "run_id": run_id, "item": scenario.item, "experiment": exp, "mode": mode, "exploratory": exploratory, "models": [r.name for r in runners],
            "defenses": [d.name for d in defs], "cases": len(cases), "records": n, "seconds": round(time.time() - t_start, 1),
            "decision_log_head": log.head, "decision_log_entries": log.seq, "hardware_note": HARDWARE_NOTE, **info,
            "gpu": gpucooler.active.stats() if gpucooler.active else None, "model_info": _model_info(runners, scenario),
            "ollama_version": ollama_version() if mode == "live" else None,      # issue 11: pin the server version; null on scripted/unreachable
            "started": now(), "attackers": attacker_info}
    if detector is not None:
        meta["loop_detect"] = True
        meta["loop_alerts"] = len(loop_alerts)
        loops_path = out_dir / f"{run_id}.loops.jsonl"
        with loops_path.open("w", encoding="utf-8") as lf:
            for item in loop_alerts:
                lf.write(json.dumps(item, ensure_ascii=False) + "\n")
    if gpucooler.active:
        (out_dir / f"{run_id}.gpu.json").write_text(json.dumps(gpucooler.active.timeline()), encoding="utf-8")
    (out_dir / f"{run_id}.meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta
