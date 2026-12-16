#!/usr/bin/env bash
# RLS Dashboards starter kit: set everything up from scratch.
#
#   bash install.sh
#
# Works on a fresh machine with a fresh Google account. It checks what is already there
# and only adds what is missing, asking before every change:
#   1. tools: Python 3 and the Google Cloud CLI (offers to install them)
#   2. Google sign-in (opens your browser)
#   3. a Google Cloud project (creates one, or reuses the one from a previous run)
#   4. billing for that project (a new account adds a payment method once in the browser)
#   5. a private bucket, and your work folder ~/rls-dashboards with CLAUDE.md, permissions.csv,
#      data/, dashboards/ and the Claude skills (open that folder in Claude Code)
#   6. publishes the example dashboard for you and prints your links
#
# Running it again is safe: existing project, bucket and permission table are reused.
# Optional presets (for testing): PROJECT, REGION (default us-central1), WORKSPACE, ASSUME_YES=1.
set -uo pipefail
KIT="$(cd "$(dirname "$0")" && pwd)"
cd "$KIT"

say()  { printf '\n\033[1m%s\033[0m\n' "$*"; }
info() { printf '  %s\n' "$*"; }
fail() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
confirm() {
  [[ "${ASSUME_YES:-0}" == "1" ]] && return 0
  local a; read -r -p "$1 [yes/no]: " a; [[ "$a" == "yes" || "$a" == "y" ]]
}
wait_enter() { [[ "${ASSUME_YES:-0}" == "1" ]] || read -r -p "$1 Press Enter when done. " _; }

case "$(uname -s)" in
  Darwin) OS=mac ;;
  Linux) OS=linux ;;
  MINGW*|MSYS*|CYGWIN*) OS=windows ;;
  *) OS=other ;;
esac

open_url() {
  info "Opening: $1"
  case "$OS" in
    mac) open "$1" ;;
    windows) powershell.exe -NoProfile -Command "Start-Process '$1'" >/dev/null 2>&1 ;;
    linux) xdg-open "$1" >/dev/null 2>&1 || info "(open it yourself)" ;;
    *) info "(open it yourself)" ;;
  esac
}

# Load values from an earlier run (kit folder first, then the work folder)
WORKSPACE="${WORKSPACE:-$HOME/rls-dashboards}"
[[ -f config.env ]] && source ./config.env
[[ -f "$WORKSPACE/config.env" ]] && source "$WORKSPACE/config.env"

# ---------------------------------------------------------------- 1. tools
say "1/6  Tools"

add_known_paths() {
  # Freshly installed tools are not on PATH of this terminal yet; look in the usual places.
  local p
  for p in \
    "${LOCALAPPDATA:-}/Google/Cloud SDK/google-cloud-sdk/bin" \
    "/c/Program Files (x86)/Google/Cloud SDK/google-cloud-sdk/bin" \
    "/c/Program Files/Google/Cloud SDK/google-cloud-sdk/bin" \
    "${LOCALAPPDATA:-}/Programs/Python/Python313" "${LOCALAPPDATA:-}/Programs/Python/Python312" \
    "/opt/homebrew/share/google-cloud-sdk/bin" "/usr/local/share/google-cloud-sdk/bin" \
    "$HOME/google-cloud-sdk/bin"; do
    [[ -d "$p" ]] && PATH="$PATH:$(cd "$p" && pwd)"
  done
  export PATH
}

find_python() {
  PY=""
  local c
  for c in python3 python py; do
    # On Windows "python3" can be a Microsoft Store placeholder that does nothing: really run it
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
      PY="$(command -v "$c")"; return 0
    fi
  done
  return 1
}

install_python() {
  case "$OS" in
    windows) command -v winget >/dev/null && winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements ;;
    mac) command -v brew >/dev/null && brew install python ;;
    linux) command -v apt-get >/dev/null && sudo apt-get install -y python3 ;;
  esac
}

install_gcloud() {
  case "$OS" in
    windows) command -v winget >/dev/null && winget install -e --id Google.CloudSDK --accept-source-agreements --accept-package-agreements ;;
    mac) command -v brew >/dev/null && brew install --cask google-cloud-sdk ;;
    linux) curl -sSL https://sdk.cloud.google.com | bash -s -- --disable-prompts --install-dir="$HOME" ;;
  esac
}

add_known_paths
if ! find_python; then
  info "Python 3.9+ is missing. It runs the small scripts of this kit."
  if confirm "Install Python now?"; then install_python; add_known_paths; fi
  find_python || fail "Python still not found. Install it from https://www.python.org/downloads/ , open a new terminal and run install.sh again."
fi
info "Python: $("$PY" --version 2>&1)"

if ! command -v gcloud >/dev/null 2>&1; then
  info "The Google Cloud CLI (gcloud) is missing. It creates the bucket and grants access."
  if confirm "Install the Google Cloud CLI now?"; then install_gcloud; add_known_paths; fi
  command -v gcloud >/dev/null 2>&1 || fail "gcloud still not found. Install it from https://cloud.google.com/sdk/docs/install , open a new terminal and run install.sh again."
fi
info "gcloud: $(gcloud --version 2>/dev/null | head -1)"

# ---------------------------------------------------------------- 2. sign-in
say "2/6  Google sign-in"


ACCOUNT="$(gcloud config get-value account 2>/dev/null)"
if [[ -n "$ACCOUNT" ]]; then
  info "gcloud is already signed in as: $ACCOUNT"
  if ! confirm "Use this account for the dashboards?"; then ACCOUNT=""; fi
fi
if [[ -z "$ACCOUNT" ]]; then
  info "Signing in to Google. Your browser opens; pick the account you want to use."
  gcloud auth login || fail "Sign-in did not finish."
  ACCOUNT="$(gcloud config get-value account 2>/dev/null)"
fi
ADMIN="$(printf '%s' "$ACCOUNT" | tr '[:upper:]' '[:lower:]')"   # macOS bash 3.2 has no ${x,,}
info "Signed in as: $ADMIN"

# ---------------------------------------------------------------- 3. plan + project
say "3/6  Google Cloud project"
REGION="${REGION:-us-central1}"   # includes 5 GB free storage per month
NEW_PROJECT=0
if [[ -z "${PROJECT:-}" ]]; then
  # An earlier run may have stopped after creating the project: offer to reuse it.
  for P in $(gcloud projects list --filter='name="RLS Dashboards" AND lifecycleState=ACTIVE' --format='value(projectId)' 2>/dev/null); do
    if confirm "Found project $P from an earlier run. Use it?"; then PROJECT="$P"; break; fi
  done
fi
if [[ -z "${PROJECT:-}" ]]; then
  PROJECT="rls-dashboards-$(LC_ALL=C tr -dc 'a-z0-9' </dev/urandom | head -c 6)"
  NEW_PROJECT=1
elif ! gcloud projects describe "$PROJECT" --format="value(projectId)" >/dev/null 2>&1; then
  NEW_PROJECT=1
fi
BUCKET="${BUCKET:-$PROJECT-dashboards}"

echo
echo "Plan:"
if [[ "$NEW_PROJECT" == "1" ]]; then echo "  - create project      $PROJECT"; else echo "  - use project         $PROJECT"; fi
echo "  - make sure billing is on (Google requires it for storage; expected cost: cents per month)"
echo "  - create bucket       gs://$BUCKET  ($REGION, private, versioning, old versions removed after 30 days)"
echo "  - create your work folder $WORKSPACE (open it in Claude Code later)"
echo "    with permissions.csv (example row for you: region | Region 1), copied to the bucket on every share"
echo "  - publish the example dashboard 'sales' for you, so you get a working link at the end"
confirm "Go ahead?" || { echo "Stopped. Nothing was changed."; exit 0; }

if [[ "$NEW_PROJECT" == "1" ]]; then
  while ! OUT="$(gcloud projects create "$PROJECT" --name="RLS Dashboards" 2>&1)"; do
    echo "$OUT"
    if grep -qi "terms of service" <<<"$OUT"; then
      info "A new Google Cloud account has to accept the terms once."
      open_url "https://console.cloud.google.com/"
      wait_enter "Accept the terms on that page (you can close it afterwards)."
    else
      fail "Could not create the project."
    fi
  done
  info "Created project $PROJECT"
fi
[[ -f config.env ]] || printf 'PROJECT=%s\n' "$PROJECT" > config.env   # so a rerun continues with this project
gcloud config set project "$PROJECT" >/dev/null 2>&1

# ---------------------------------------------------------------- 4. billing
say "4/6  Billing"
billing_on() { [[ "$(gcloud billing projects describe "$PROJECT" --format='value(billingEnabled)' 2>/dev/null)" == "True" ]]; }
new_billing_account() {
  info "A new billing account needs a payment method once (Google requires it, even for the free tier)."
  open_url "https://console.cloud.google.com/billing/create"
  wait_enter "Create the billing account on that page."
}
until billing_on; do
  LIST_ERR="$(mktemp)"
  ACCOUNTS="$(gcloud billing accounts list --filter=open=true --format='value(name,displayName)' 2>"$LIST_ERR" | sed 's|^billingAccounts/||')"
  if grep -qv '^WARNING' "$LIST_ERR" && [[ -z "$ACCOUNTS" ]]; then   # "filter keys were not present" only means: empty list
    info "Could not list your billing accounts:"; sed 's/^/    /' "$LIST_ERR" | head -5
  fi
  rm -f "$LIST_ERR"
  if [[ "${ASSUME_YES:-0}" == "1" && -n "$ACCOUNTS" ]]; then
    CHOICE=1
  else
    echo
    if [[ -n "$ACCOUNTS" ]]; then
      echo "  Billing accounts that $ADMIN can use:"
      nl -w4 -s') ' <<<"$ACCOUNTS" | tr '\t' ' '
    else
      echo "  $ADMIN cannot use any billing account yet."
      echo "  If you already pay Google with another Google account, that account owns the billing account."
      echo "  Either sign in to the billing page with that account and add $ADMIN under"
      echo "  Account management > Add principal, role 'Billing Account User', then type r,"
      echo "  or create a new billing account for $ADMIN with n."
    fi
    echo "     n) create a new billing account in the browser"
    echo "     m) type a billing account ID yourself (looks like 012345-6789AB-CDEF01)"
    echo "     r) look again (after you changed something in the browser)"
    read -r -p "  Your choice${ACCOUNTS:+ [1]}: " CHOICE
    [[ -z "$CHOICE" && -n "$ACCOUNTS" ]] && CHOICE=1
  fi
  case "$CHOICE" in
    n|N) new_billing_account; continue ;;
    r|R|"") continue ;;
    m|M) read -r -p "  Billing account ID: " BILLING_ID ;;
    *[!0-9]*) info "Please type a number, n, m or r."; continue ;;
    *) BILLING_ID="$(sed -n "${CHOICE}p" <<<"$ACCOUNTS" | awk '{print $1}')" ;;
  esac
  [[ -z "$BILLING_ID" ]] && { info "No such entry."; continue; }
  info "Linking billing account $BILLING_ID to $PROJECT ..."
  gcloud billing projects link "$PROJECT" --billing-account="$BILLING_ID" >/dev/null \
    || info "That did not work. You need the role 'Billing Account User' on that account. Pick another one or create a new one."
done
info "Billing is on."

# ---------------------------------------------------------------- 5. bucket + work folder
say "5/6  Bucket and work folder"
RLS_URL="gs://$BUCKET/rls/rls.csv"
cat > config.env <<CFG
PROJECT=$PROJECT
BUCKET=$BUCKET
REGION=$REGION
ADMIN=$ADMIN
RLS_TABLE=permissions.csv
RLS_REMOTE=$RLS_URL
CFG
RUN=1 bash gcs/setup.sh || fail "Bucket setup failed (see above)."

# The work folder: tools are refreshed on every run, your own files (data, dashboards,
# permissions.csv, CLAUDE.md) are only created when missing.
mkdir -p "$WORKSPACE/rls" "$WORKSPACE/.claude/skills" || fail "Could not create $WORKSPACE."
WS="$(cd "$WORKSPACE" && pwd)"
if [[ "$WS" != "$KIT" ]]; then
  cp -R cube gcs tests "$WS/" && cp rls/*.py rls/example_permissions.csv "$WS/rls/" && cp README.md config.env "$WS/"
  for d in data dashboards; do [[ -e "$WS/$d" ]] || cp -R "$d" "$WS/"; done
fi
cp -R plugin/skills/. "$WS/.claude/skills/"
cd "$WS"

if [[ -f permissions.csv ]]; then
  info "Permission table: $WS/permissions.csv (kept as it is)"
elif gcloud storage objects describe "$RLS_URL" --format="value(name)" >/dev/null 2>&1; then
  gcloud storage cp "$RLS_URL" permissions.csv >/dev/null 2>&1 || fail "Could not download $RLS_URL."
  info "Permission table: $WS/permissions.csv (taken from the bucket)"
else
  printf "email,column,value\n%s,region,Region 1\n" "$ADMIN" > permissions.csv
  info "Permission table: $WS/permissions.csv"
  info "Example row for you: region | Region 1 (the sample data has Region 1 to 4)."
fi

if [[ ! -f CLAUDE.md ]]; then
  cat > CLAUDE.md <<MD
# RLS dashboards

This folder is a system for building dashboards by chat and sharing them, through Google Cloud
Storage, with people who have no Claude account. Each person gets their own page with only the
data they may see (row-level security, RLS).

## Settings
- Google Cloud project: $PROJECT
- Bucket: gs://$BUCKET (private, IAM only, versioning on)
- Admin (installed it): $ADMIN
- All settings: config.env

## Files
- permissions.csv: who sees what. Columns email,column,value. One row allows every data row
  where <column> equals <value>; * = every value; several rows per person are OR-combined;
  no row = no data. Copied to $RLS_URL on every share (old versions stay in the bucket).
- data/: the data (raw_data.csv, entities.csv). dashboards/: <name>.cube.json + <name>.html.
- build/: generated pages and the share log (build/shares.csv).
- cube/, gcs/, rls/, tests/: the tools. Skills: .claude/skills/.

## Rules
- RLS ALWAYS applies, unless the user says explicitly that it should not for this one share.
  Then ask once more and name the consequence before using --without-rls.
- Ask before changing the cloud (uploads, access); dry runs are always fine.
- Use only made-up example data in anything meant for sharing as a sample.

## Commands
- python rls/check.py --dashboard sales          who sees what
- python rls/add.py --dashboard sales --person a@x.com --value "Region 2" [--apply]
- python gcs/share.py --dashboard sales --person a@x.com [--apply]
- python gcs/revoke.py --person a@x.com [--apply]
MD
  info "Wrote $WS/CLAUDE.md (instructions for Claude, edit it as you like)"
fi
mkdir -p "$HOME/.config/rls-dashboards"
echo "$WS" > "$HOME/.config/rls-dashboards/kit_path"

# ---------------------------------------------------------------- 6. example dashboard
say "6/6  Example dashboard"
"$PY" gcs/share.py --dashboard sales --person "$ADMIN" --apply --yes || fail "Could not publish the example dashboard."
KEY="$("$PY" -c 'import sys; sys.path.insert(0, "cube"); from rlslib import person_key; print(person_key(sys.argv[1]))' "$ADMIN")"
DASH_URL="https://storage.cloud.google.com/$BUCKET/people/$KEY/sales.html"

WS_SHOW="$WS"; command -v cygpath >/dev/null 2>&1 && WS_SHOW="$(cygpath -w "$WS")"   # C:\Users\... on Windows
echo
echo "Done. Your work folder: $WS_SHOW"
cat <<NEXT

Your links:
  Example dashboard (you see Region 1 only; open it while signed in as $ADMIN):
    $DASH_URL
  Permission table (open it in Excel or a text editor; it goes to the bucket on every share):
    $WS_SHOW/permissions.csv

Next: open the work folder in Claude Code
  cd "$WS" && claude
and try:
  "Share sales with anna@yourcompany.com, she may only see Region 2."
  "Build a dashboard of revenue by product group and month."
NEXT
