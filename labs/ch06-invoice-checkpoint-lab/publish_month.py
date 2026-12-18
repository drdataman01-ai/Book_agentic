"""Publish November's invoices to the Pub/Sub topic that triggers the deployed workflow.

    python publish_month.py --project $PROJECT --limit 500
    python publish_month.py --project $PROJECT            # all 9,500

The deployed service must be in shadow mode (SHADOW_MODE=true). Each
message is the same one shadow_run.py delivers on your computer.
"""
import argparse
import json
from pathlib import Path

from google.cloud import pubsub_v1

LAB = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--project", required=True)
parser.add_argument("--topic", default="invoices")
parser.add_argument("--limit", type=int)
args = parser.parse_args()

publisher = pubsub_v1.PublisherClient()
topic = publisher.topic_path(args.project, args.topic)
messages = [json.loads(l) for l in (LAB / "meridian/data/month.jsonl").open()]
messages = messages[:args.limit] if args.limit else messages
futures = [publisher.publish(topic, json.dumps(m).encode(), source="shadow") for m in messages]
for f in futures:
    f.result()
print(f"published {len(messages):,} invoices to {topic}")
