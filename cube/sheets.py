"""Minimal Google Sheets access for the RLS table, using your gcloud sign-in. Standard library only.

Needs a gcloud login with Drive access:   gcloud auth login --enable-gdrive-access
Requests are billed to (and the Sheets API must be enabled in) your project: PROJECT in config.env.
"""
import json
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request

API = "https://sheets.googleapis.com/v4/spreadsheets"


class SheetsError(Exception):
    pass


def _token() -> str:
    gcloud = shutil.which("gcloud") or "gcloud"
    r = subprocess.run([gcloud, "auth", "print-access-token"], capture_output=True, text=True)
    if r.returncode:
        raise SheetsError("gcloud could not give an access token. Run: gcloud auth login --enable-gdrive-access")
    return r.stdout.strip()


def _call(method, url, project, body=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Authorization", f"Bearer {_token()}")
    req.add_header("x-goog-user-project", project)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")
        hint = ""
        if e.code == 403 and "scope" in text.lower():
            hint = " Your gcloud login has no Drive access. Run: gcloud auth login --enable-gdrive-access"
        elif e.code == 403 and "has not been used" in text:
            hint = f" Enable the API: gcloud services enable sheets.googleapis.com --project={project}"
        raise SheetsError(f"Sheets API {e.code}: {text[:300]}{hint}") from None


def create(project, title, rows) -> str:
    """Create a spreadsheet with one tab 'rls' holding rows (first row = header). Returns its ID."""
    body = {"properties": {"title": title}, "sheets": [{"properties": {"title": "rls"}}]}
    sid = _call("POST", API, project, body)["spreadsheetId"]
    append(project, sid, rows)
    return sid


def read(project, sheet_id) -> list:
    url = f"{API}/{sheet_id}/values/{urllib.parse.quote('rls!A:C')}"
    return _call("GET", url, project).get("values", [])


def append(project, sheet_id, rows):
    url = f"{API}/{sheet_id}/values/{urllib.parse.quote('rls!A:C')}:append?valueInputOption=RAW"
    _call("POST", url, project, {"values": rows})


def url(sheet_id) -> str:
    return f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit"
