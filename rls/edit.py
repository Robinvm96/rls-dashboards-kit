"""Edit the permission table by hand: open it in your editor, check it, save it.

    python3 rls/edit.py [--rls permissions.csv | gs://<bucket>/rls/rls.csv]

Default is RLS_TABLE from config.env (permissions.csv in the work folder). For a table in the
bucket it downloads first and uploads only if nobody changed the file in the meantime.
"""
import argparse
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cube"))
from rlslib import RlsError, read_rls_rows, rls_source  # noqa: E402


def open_editor(path):
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    system = platform.system()
    if editor:
        subprocess.run([*editor.split(), str(path)])
        return
    if system == "Windows" or os.environ.get("MSYSTEM"):
        subprocess.Popen(["notepad.exe", str(path)])
    elif system == "Darwin":
        subprocess.Popen(["open", "-t", str(path)])
    elif shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", str(path)])
    else:
        subprocess.run([shutil.which("nano") or "vi", str(path)])
        return
    input("Save the file in the editor, close it, then press Enter here. ")


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--rls", default=None, help="default: RLS_TABLE from config.env")
    source = p.parse_args(argv).rls or rls_source()
    remote = source.startswith("gs://")
    if not remote and source.startswith("sheet:"):
        sys.exit("The table is a Google Sheet: edit it in the browser.")
    if remote:
        import gcs_table
        gen = gcs_table.generation(source)
        text = gcs_table.read(source)
    else:
        text = Path(source).read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d) / "rls.csv"
        tmp.write_text(text, encoding="utf-8", newline="")
        print(f"Permission table: {source}\nColumns: email,column,value  (value * = everything)")
        while True:
            open_editor(tmp)
            new = tmp.read_text(encoding="utf-8-sig")
            if new == text:
                print("No changes. Nothing uploaded.")
                return
            try:
                rows = read_rls_rows(tmp)
                break
            except RlsError as e:
                print(f"Problem: {e}")
                if input("Open the editor again? [yes/no]: ").strip().lower() not in ("y", "yes"):
                    print("Nothing uploaded.")
                    return
        if remote:
            gcs_table.write(source, new, if_generation=gen)
        else:
            Path(source).write_text(new, encoding="utf-8")
    print(f"Saved {len(rows)} rule(s) to {source}.")
    print("Next: python3 rls/check.py --dashboard <name>, then share again so the pages match.")


if __name__ == "__main__":
    main()
