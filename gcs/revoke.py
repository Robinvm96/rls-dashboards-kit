"""Revoke a person's access: remove their IAM binding and delete their pages.

    python3 gcs/revoke.py --person a@example.com [--apply]

Dry run by default. Older object versions stay in the bucket until the lifecycle rule
removes them (30 days), but the person can no longer read anything once the binding is gone.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cube"))
sys.path.insert(0, str(ROOT / "gcs"))
from rlslib import load_config, person_key  # noqa: E402
from share import condition, run  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--person", required=True)
    p.add_argument("--apply", action="store_true")
    a = p.parse_args(argv)
    bucket = load_config()["BUCKET"]
    k = person_key(a.person)
    run(["gcloud", "storage", "buckets", "remove-iam-policy-binding", f"gs://{bucket}",
         f"--member=user:{a.person.strip().lower()}", "--role=roles/storage.objectViewer",
         f"--condition={condition(bucket, k)}"], a.apply)
    run(["gcloud", "storage", "rm", "--recursive", f"gs://{bucket}/people/{k}/"], a.apply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
