"""Publish a new policy version, as People Operations' workflow would (Lab step 7).

    python publish.py data/updates/annual-leave-v8.json            # local index
    python publish.py data/updates/annual-leave-v8.json --cloud    # your buckets

The metadata is validated first; an invalid entry is not published. The new
version replaces the old one in the manifest, so the grounded design stops
retrieving the old text. The file is also added to the library, where the
sample design will find both versions after its next daily sync.

On Google Cloud, writing the manifest to the manifest bucket emits the event
that starts the importer (README, step 7). To undo a local publish, run
`python make_data.py`, which rebuilds the library from scratch.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

from validate_manifest import problems

LAB = Path(__file__).resolve().parent
MANIFEST = LAB / "data/manifests/policies.jsonl"
SAMPLE_FILES = LAB / "data/manifests/sample_files.txt"


def cloud_manifest(bucket: str) -> str:
    return MANIFEST.read_text().replace("gs://BUCKET/", f"gs://{bucket}/")


def main(args) -> int:
    meta_path = Path(args.update)
    update = json.loads(meta_path.read_text())
    text = meta_path.with_suffix(".txt").read_text()
    if found := problems(update, text):
        print(f"BLOCKED {update['id']}: " + "; ".join(found))
        return 1

    slug = meta_path.stem
    rel = f"{update['folder']}/{slug}.txt"
    (LAB / "data/library" / rel).write_text(text)
    entries = [json.loads(line) for line in MANIFEST.read_text().splitlines()]
    entries = [e for e in entries if e["id"] not in (update["replaces"], update["id"])]
    entries.append({"id": update["id"], "structData": update["structData"],
                    "content": {"mimeType": "text/plain", "uri": f"gs://BUCKET/{rel}"}})
    MANIFEST.write_text("".join(json.dumps(e) + "\n" for e in entries))
    files = set(SAMPLE_FILES.read_text().split()) | {rel}
    SAMPLE_FILES.write_text("\n".join(sorted(files)) + "\n")

    if args.cloud:
        from google.cloud import storage
        client = storage.Client(project=os.environ.get("PROJECT"))
        library, manifest_bucket = os.environ["LIBRARY_BUCKET"], os.environ["MANIFEST_BUCKET"]
        client.bucket(library).blob(rel).upload_from_string(text, content_type="text/plain")
        client.bucket(manifest_bucket).blob("policies.jsonl").upload_from_string(
            cloud_manifest(library), content_type="application/json")
        print(f"uploaded gs://{library}/{rel} and gs://{manifest_bucket}/policies.jsonl")

    stamp = time.time()
    (LAB / "data/updates/last_published.json").write_text(
        json.dumps({"id": update["id"], "published_at": stamp}) + "\n")
    print(f"published {update['id']} (replaces {update['replaces']}) at {time.ctime(stamp)}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("update", help="the new version's .json metadata file")
    parser.add_argument("--cloud", action="store_true",
                        help="upload to LIBRARY_BUCKET and MANIFEST_BUCKET")
    sys.exit(main(parser.parse_args()))
