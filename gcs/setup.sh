#!/usr/bin/env bash
# One-time bucket setup. Normally called by install.sh.
#
#   bash gcs/setup.sh             # dry run: only prints the commands
#   RUN=1 bash gcs/setup.sh       # really runs them (creates billable resources, cents per month)
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source ./config.env

run() {
  printf '\n$ %s\n' "$*"
  if [[ "${RUN:-0}" == "1" ]]; then "$@"; fi
}

[[ "${RUN:-0}" == "1" ]] || echo "DRY RUN: nothing is executed. Start with RUN=1 to apply."

# 1. Enable the Cloud Storage API
run gcloud services enable storage.googleapis.com --project="$PROJECT"

# 2. Bucket: one region, IAM only (no per-object ACLs), public access blocked.
#    Running install.sh again is safe: an existing bucket of yours is kept as it is.
if [[ "${RUN:-0}" == "1" ]] && gcloud storage buckets describe "gs://$BUCKET" --format="value(name)" >/dev/null 2>&1; then
  printf '\nBucket gs://%s already exists, not creating it again.\n' "$BUCKET"
else
run gcloud storage buckets create "gs://$BUCKET" \
  --project="$PROJECT" --location="$REGION" \
  --uniform-bucket-level-access --public-access-prevention \
  --default-storage-class=STANDARD
fi

# 3. Object Versioning: overwritten pages stay recoverable as older versions
run gcloud storage buckets update "gs://$BUCKET" --versioning

# 4. Don't keep old versions forever: delete after 30 days or beyond 3 older versions
LIFECYCLE="$(mktemp)"
cat > "$LIFECYCLE" <<'JSON'
{"rule": [
  {"action": {"type": "Delete"}, "condition": {"isLive": false, "daysSinceNoncurrentTime": 30}},
  {"action": {"type": "Delete"}, "condition": {"isLive": false, "numNewerVersions": 3}}
]}
JSON
run gcloud storage buckets update "gs://$BUCKET" --lifecycle-file="$LIFECYCLE"

# 5. Check
run gcloud storage buckets describe "gs://$BUCKET" \
  --format="yaml(name,location,versioning_enabled,uniform_bucket_level_access,public_access_prevention,lifecycle_config)"
