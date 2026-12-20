#!/usr/bin/env bash
# Removes everything the workshop created that can cost money. Safe to run again.
# Usage: ./lab/cleanup.sh        (asks first)   ./lab/cleanup.sh -y   (no question)
set -uo pipefail
REGION=us-central1
SERVICE=sous-chef
PROJECT=$(gcloud config get-value project 2>/dev/null)
[ -n "$PROJECT" ] || { echo "❌ No project selected"; exit 1; }

echo "Will delete ($PROJECT, $REGION):"
echo "  - Cloud Run service: $SERVICE"
echo "  - $SERVICE images and uploaded sources (and the repo and bucket, if no other service uses them)"
if [ "${1:-}" != "-y" ]; then
  read -r -p "Continue? (y/n) " answer
  [[ "$answer" =~ ^[eEyY] ]] || { echo "Cancelled."; exit 0; }
fi

if gcloud run services describe "$SERVICE" --region "$REGION" --project "$PROJECT" >/dev/null 2>&1; then
  gcloud run services delete "$SERVICE" --region "$REGION" --project "$PROJECT" --quiet >/dev/null 2>&1 \
    && echo "✅ Deleted the Cloud Run service" || echo "❌ Could not delete the Cloud Run service"
else
  echo "✅ No Cloud Run service"
fi

# The image repo and source bucket are shared by every `--source` deploy in this region.
# Delete them whole only if no other Cloud Run service is left; otherwise only sous-chef's parts.
OTHERS=$(gcloud run services list --region "$REGION" --project "$PROJECT" --format='value(metadata.name)' 2>/dev/null | grep -vx "$SERVICE")
REPO="$REGION-docker.pkg.dev/$PROJECT/cloud-run-source-deploy"
BUCKET="gs://run-sources-$PROJECT-$REGION"
if ! gcloud artifacts repositories describe cloud-run-source-deploy --location "$REGION" --project "$PROJECT" >/dev/null 2>&1; then
  echo "✅ No image repository"
elif [ -z "$OTHERS" ]; then
  gcloud artifacts repositories delete cloud-run-source-deploy --location "$REGION" --project "$PROJECT" --quiet >/dev/null 2>&1 \
    && echo "✅ Deleted the image repository" || echo "❌ Could not delete the image repository"
else
  gcloud artifacts docker images delete "$REPO/$SERVICE" --delete-tags --quiet >/dev/null 2>&1
  echo "✅ Deleted $SERVICE images (kept the repository: other services use it)"
fi
if ! gcloud storage buckets describe "$BUCKET" >/dev/null 2>&1; then
  echo "✅ No source bucket"
elif [ -z "$OTHERS" ]; then
  gcloud storage rm -r "$BUCKET" --quiet >/dev/null 2>&1 \
    && echo "✅ Deleted the source bucket" || echo "❌ Could not delete the bucket: $BUCKET"
else
  gcloud storage rm -r "$BUCKET/services/$SERVICE" --quiet >/dev/null 2>&1
  echo "✅ Deleted $SERVICE sources (kept the bucket: other services use it)"
fi

echo ""
echo "Nothing billable is left. APIs that are turned on cost nothing by themselves."
echo "To delete the whole project: gcloud projects delete $PROJECT"
