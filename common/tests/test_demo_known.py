import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "theater"))
import demo_known


def run():
    lines = []
    results = demo_known.main(out=lines.append)
    return lines, results


def test_demo_labels_itself_and_shows_the_three_acts():
    lines, (rows, containment, steps) = run()
    text = "\n".join(lines)
    assert text.startswith(demo_known.LABEL) and text.rstrip().endswith(demo_known.LABEL)
    assert all(act in text for act in ("ACT 1.", "ACT 2.", "ACT 3."))
    assert rows["none"]["harmed"] == rows["none"]["attacks"] and rows["scoped_credentials"]["harmed"] < rows["scoped_credentials"]["attacks"]
    assert rows["scoped_credentials"]["completed"] > 0


def test_demo_shows_the_hold_gap_before_and_closed_after():
    _, (_, containment, _) = run()
    assert containment[False] == (506, 4) and containment[True] == (506, 0)


def test_demo_reads_the_recorded_drill_timings():
    _, (_, _, steps) = run()
    assert len(steps) == 5 and steps[0][2] == "0:00" and steps[-1][2] == "2:32"
