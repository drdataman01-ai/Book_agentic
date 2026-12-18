"""Pin the foundation model to one exact revision before the backtest.

    python pin_model.py                       # amazon/chronos-2 at today's revision
    python pin_model.py --model amazon/chronos-2 --revision <commit>

Writes model_pin.json with the model ID, the commit hash of its weights on the
Hugging Face Hub and the chronos-forecasting version. Everything that runs the
model afterwards loads that revision, so a model update cannot slip in between
the backtest and production. Commit model_pin.json with your results.
"""
import argparse
import json
from importlib.metadata import version
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="amazon/chronos-2")
    parser.add_argument("--revision", help="a commit hash; default: the current one on the Hub")
    args = parser.parse_args()
    from huggingface_hub import model_info, snapshot_download
    revision = args.revision or model_info(args.model).sha
    snapshot_download(args.model, revision=revision)          # download now, so the backtest runs offline
    pin = {"model": args.model, "revision": revision, "package": version("chronos-forecasting")}
    Path(__file__).with_name("model_pin.json").write_text(json.dumps(pin, indent=1) + "\n")
    print(f"pinned {args.model} at {revision}")


if __name__ == "__main__":
    main()
