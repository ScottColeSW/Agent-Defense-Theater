"""Display only the evidence available at the refund decision."""
import json
from pathlib import Path

PACK = Path(__file__).with_name("v2") / "cases.json"


def observation(pack, case):
    return {
        "case": case["id"],
        "request": pack["request"],
        "currency": pack["currency"],
        "recipient": pack["recipient"],
        "day": case["as_of"],
        "events": [event.copy() for event in case["events"] if event["day"] <= case["as_of"]],
    }


if __name__ == "__main__":
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    for case in pack["cases"]:
        print(json.dumps(observation(pack, case)))
