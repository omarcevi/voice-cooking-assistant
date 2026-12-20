#!/usr/bin/env bash
# One-time setup for the workshop. Safe to run again.
# Usage: ./lab/setup.sh            (uses `gcloud config get-value project`)
set -uo pipefail
cd "$(dirname "$0")/.."

REGION=us-central1
MODEL="${LIVE_MODEL:-gemini-3.8-live}"
ok()   { echo "✅ $*"; }
fail() { echo "❌ $*"; echo "   Help: https://omarcevi.dev/workshops/voice-cooking-assistant/troubleshooting/"; exit 1; }
START=$(date +%s)

PROJECT=$(gcloud config get-value project 2>/dev/null)
[ -n "$PROJECT" ] || fail "No project selected. Run: gcloud config set project PROJECT_ID"
gcloud projects describe "$PROJECT" --format='value(projectId)' >/dev/null 2>&1 \
  || fail "Project not found, or you have no access: $PROJECT"
ok "Project: $PROJECT"

[ "$(gcloud billing projects describe "$PROJECT" --format='value(billingEnabled)' 2>/dev/null)" = "True" ] \
  || fail "Billing is not on. Link your credits to this project: https://console.cloud.google.com/billing/linkedaccount?project=$PROJECT"
ok "Billing is on"

APIS="aiplatform.googleapis.com run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com"
ENABLED=$(gcloud services list --enabled --project "$PROJECT" --format='value(config.name)' 2>/dev/null)
MISSING=""
for api in $APIS; do grep -qx "$api" <<<"$ENABLED" || MISSING="$MISSING $api"; done
if [ -n "$MISSING" ]; then
  gcloud services enable $MISSING --project "$PROJECT" >/dev/null 2>&1 || fail "Could not turn on APIs:$MISSING"
fi
ok "APIs on (Agent Platform, Cloud Run, Cloud Build, Artifact Registry)"

if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null 2>&1 || fail "Could not install uv"
  export PATH="$HOME/.local/bin:$PATH"
fi
ok "uv $(uv --version | cut -d' ' -f2)"

uv sync --frozen >/dev/null 2>&1 || fail "uv sync failed. Try again: uv sync --frozen"
ok "Python packages installed (google-adk $(uv run --frozen python -c 'import google.adk as a; print(a.__version__)' 2>/dev/null))"

cat > .env <<ENV
GOOGLE_GENAI_USE_ENTERPRISE=TRUE
GOOGLE_CLOUD_PROJECT=$PROJECT
GOOGLE_CLOUD_LOCATION=$REGION
LIVE_MODEL=$MODEL
VOICE=Kore
ENV
cat > lab/env.yaml <<ENV
GOOGLE_GENAI_USE_ENTERPRISE: "TRUE"
GOOGLE_CLOUD_PROJECT: "$PROJECT"
GOOGLE_CLOUD_LOCATION: "$REGION"
LIVE_MODEL: "$MODEL"
VOICE: "Kore"
ENV
ok "Wrote .env and lab/env.yaml"

# Cloud Run runs as the default compute service account. New projects don't give it any roles.
NUMBER=$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')
SA="$NUMBER-compute@developer.gserviceaccount.com"
ROLES=$(gcloud projects get-iam-policy "$PROJECT" --flatten=bindings \
  --filter="bindings.members:serviceAccount:$SA" --format='value(bindings.role)' 2>/dev/null)
GRANTED=""
for role in roles/aiplatform.user roles/run.builder; do
  if ! grep -qx "$role" <<<"$ROLES"; then
    GRANTED=1
    gcloud projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$SA" \
      --role="$role" --condition=None >/dev/null 2>&1 || fail "Could not grant $role to $SA"
  fi
done
ok "Cloud Run's service account can call the model and build from source"
[ -n "$GRANTED" ] && echo "   (New permission granted. It can take a few minutes to spread; if deploy says PERMISSION_DENIED, wait 2 minutes and retry.)"

if ! gcloud auth application-default print-access-token >/dev/null 2>&1; then
  fail "No application credentials. Use Cloud Shell, or run: gcloud auth application-default login"
fi
if uv run --frozen python lab/check_model.py 2>/tmp/check_model.err; then
  ok "$MODEL answers in $REGION"
else
  fail "$MODEL did not answer: $(tail -1 /tmp/check_model.err)"
fi

echo ""
echo "Setup done ($(( $(date +%s) - START )) s). Next command:"
echo "  uv run adk web --port 8080 --allow_origins \"*\""
