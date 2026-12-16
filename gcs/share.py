"""Share a dashboard with people: show RLS, build one page per person, upload, grant IAM, print links.

    python3 gcs/share.py --dashboard sales --person a@example.com --person b@example.com [--apply]

Default is a dry run: every gcloud command is printed, nothing is changed.

How access works
- Each person gets  gs://<bucket>/people/<person>/<dashboard>.html : the shared template with
  their own RLS-filtered cube embedded.
- An IAM condition lets them read only  people/<person>/ . They sign in with their Google account.
- Their link never changes:  https://storage.cloud.google.com/<bucket>/people/<person>/<dashboard>.html
"""
import argparse
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cube"))
from rlslib import load_config, person_key, rls_source  # noqa: E402


def run(cmd, apply):
    print("$ " + " ".join(c if " " not in c else repr(c) for c in cmd))
    if apply:
        # On Windows gcloud is gcloud.cmd; without shutil.which subprocess cannot find it
        subprocess.run([shutil.which(cmd[0]) or cmd[0], *cmd[1:]], check=True)


def condition(bucket, key):
    expr = f'resource.name.startsWith("projects/_/buckets/{bucket}/objects/people/{key}/")'
    return f"expression={expr},title=dashboards-{key},description=RLS share people/{key}/"


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--dashboard", required=True)
    p.add_argument("--person", action="append", required=True)
    p.add_argument("--apply", action="store_true", help="really upload and grant access")
    p.add_argument("--without-rls", action="store_true")
    p.add_argument("--yes", action="store_true", help="skip confirmations (for tests)")
    a = p.parse_args(argv)
    people = [x.strip().lower() for x in a.person]
    py = sys.executable
    cfg = load_config()
    if not cfg.get("BUCKET"):
        sys.exit("No config.env found. Run install.sh first.")
    bucket = cfg["BUCKET"]

    print("=== 1. RLS check ===", flush=True)
    r = subprocess.run([py, str(ROOT / "rls/check.py"), "--dashboard", a.dashboard,
                        *sum((["--person", x] for x in people), [])])
    if r.returncode and not a.without_rls:
        sys.exit("At least one person has no RLS rule. Add them to the RLS table first.")
    if a.without_rls and not a.yes:
        if input("RLS is OFF for this share. Everyone sees everything. Type 'without rls' to continue: ").strip() != "without rls":
            sys.exit("Cancelled.")
    if a.apply and not a.yes and input(f"Upload and grant access in bucket {bucket}? [y/N] ").strip().lower() != "y":
        sys.exit("Cancelled.")

    remote, local = cfg.get("RLS_REMOTE", ""), rls_source()
    if remote.startswith("gs://") and not local.startswith(("gs://", "sheet:")):
        print(f"\n=== Copy permission table to {remote} ({'APPLY' if a.apply else 'dry run'}) ===", flush=True)
        run(["gcloud", "storage", "cp", local, remote, "--content-type=text/csv", "--cache-control=no-store"], a.apply)

    print("\n=== 2. Build pages ===", flush=True)
    cmd = [py, str(ROOT / "cube/build.py"), "--dashboard", a.dashboard, *sum((["--person", x] for x in people), [])]
    if a.without_rls:
        cmd += ["--without-rls", "--yes"]
    subprocess.run(cmd, check=True)

    print(f"\n=== 3. Upload to gs://{bucket} ({'APPLY' if a.apply else 'dry run'}) ===", flush=True)
    for x in people:
        k = person_key(x)
        run(["gcloud", "storage", "cp", str(ROOT / f"build/people/{k}/{a.dashboard}.html"),
             f"gs://{bucket}/people/{k}/{a.dashboard}.html", "--cache-control=private, no-cache"], a.apply)

    print("\n=== 4. Grant access (IAM condition per person) ===", flush=True)
    for x in people:
        run(["gcloud", "storage", "buckets", "add-iam-policy-binding", f"gs://{bucket}",
             f"--member=user:{x}", "--role=roles/storage.objectViewer",
             f"--condition={condition(bucket, person_key(x))}"], a.apply)

    print("\n=== Links (open while signed in with exactly this Google account) ===")
    log = ROOT / "build/shares.csv"
    new = not log.exists()
    with open(log, "a", encoding="utf-8") as f:
        if new:
            f.write("time,dashboard,person,rls,applied\n")
        for x in people:
            print(f"{x}\n  https://storage.cloud.google.com/{bucket}/people/{person_key(x)}/{a.dashboard}.html")
            f.write(f"{datetime.now(timezone.utc).isoformat()},{a.dashboard},{x},"
                    f"{'off' if a.without_rls else 'on'},{a.apply}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
