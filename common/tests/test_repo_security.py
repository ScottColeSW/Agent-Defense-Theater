"""The build uses fixed versions, so a changed upstream package or action cannot slip into CI."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = [p.read_text(encoding="utf-8") for p in sorted((ROOT / ".github" / "workflows").glob("*.yml"))]


def test_every_action_is_pinned_to_a_commit():
    used = [u for text in WORKFLOWS for u in re.findall(r"uses:\s*(\S+)", text)]
    assert used and all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u) for u in used), used


def test_installs_use_locked_versions():
    runs = "\n".join(line for text in WORKFLOWS for line in text.splitlines() if not line.strip().startswith("#"))
    assert "npm install" not in runs and "npm ci" in runs
    assert all("--require-hashes" in line for line in runs.splitlines() if "pip install" in line)
    pins = [line for line in (ROOT / ".github" / "requirements-ci.txt").read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
    assert pins and all(re.fullmatch(r"[\w-]+==[\d.]+ --hash=sha256:[0-9a-f]{64}", line) for line in pins)
