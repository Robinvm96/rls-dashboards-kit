"""Read and append to the RLS table stored as a CSV object in your bucket (gs://<bucket>/rls/rls.csv).

Uses gcloud, no extra permissions beyond the bucket. Object Versioning keeps every earlier
version, so the bucket doubles as a history of who got which permission when.
"""
import shutil
import subprocess
import tempfile
from pathlib import Path


class GcsTableError(Exception):
    pass


def _gcloud(*args, capture=True):
    r = subprocess.run([shutil.which("gcloud") or "gcloud", *args], capture_output=capture, text=True)
    if r.returncode:
        raise GcsTableError((r.stderr or r.stdout or "").strip()[:400])
    return r.stdout


def read(url) -> str:
    return _gcloud("storage", "cat", url)


def generation(url) -> str:
    return _gcloud("storage", "objects", "describe", url, "--format=value(generation)").strip()


def write(url, text, if_generation=None):
    """Upload text; with if_generation the upload fails if someone changed the file meanwhile."""
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d) / "rls.csv"
        tmp.write_text(text, encoding="utf-8", newline="")
        args = ["storage", "cp", str(tmp), url, "--content-type=text/csv", "--cache-control=no-store"]
        if if_generation:
            args.append(f"--if-generation-match={if_generation}")
        _gcloud(*args)


def append(url, rows):
    gen = generation(url)
    text = read(url)
    if text and not text.endswith("\n"):
        text += "\n"
    text += "".join(",".join(r) + "\n" for r in rows)
    write(url, text, if_generation=gen)
