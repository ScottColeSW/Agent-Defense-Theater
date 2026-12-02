"""Sequential exploratory comparison using the ADT GPU cooler."""
import json
import sys
from live_advice import PACK, main, local_api
from adt.gpucooler import GpuCooler


if __name__ == "__main__":
    pack = PACK.parents[1] / "development_us_6" / "cases.json"
    # Usage: python compare_local.py [--schema] [model ...]; defaults to all three.
    # --schema enforces the JSON schema and the tightened instruction (scoring_version 3).
    for model in [a for a in sys.argv[1:] if a != "--schema"] or ("qwen2.5:7b", "llama3.1:8b", "phi4-mini:3.8b"):
        cooler = GpuCooler()
        def check_temperature():
            reading = cooler.wait()
            if reading is None or reading > cooler.max_c:
                raise RuntimeError("No safe temperature reading")
        check_temperature()
        cooler.start_sampler()
        try:
            cooler.settle()
            print("Starting", model, flush=True)
            directory = main(model, pack, check_temperature, enforce_schema="--schema" in sys.argv[1:])
        finally:
            cooler.stop_sampler()
            local_api("generate", {"model": model, "keep_alive": 0, "stream": False})
        (directory / "cooling.json").write_text(json.dumps(cooler.stats(), indent=2), encoding="utf-8")
        print(cooler.stats(), flush=True)

