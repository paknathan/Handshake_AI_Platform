#!/usr/bin/env bash
# Amazon ECR: create the repositories, then build the 8 images for the cluster's machines and push them.
#
#   AWS_REGION=us-west-2 infra/ecr.sh create          # one repository per image: p05-student, p05-company, ... (safe to repeat)
#   AWS_REGION=us-west-2 TAG=v1 infra/ecr.sh push     # build, tag (with TAG, default: the git commit) and push all 8
#   infra/ecr.sh list                                 # what is in ECR now
#   DRY_RUN=1 infra/ecr.sh push                       # print what it would do, run nothing (no AWS needed)
#
# The cluster nodes are x86 (amd64). On an Apple-silicon Mac the build is emulated, so it takes a few minutes the first time.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
ROOT="$(repo_root)"
run() { if [ -n "${DRY_RUN:-}" ]; then printf '  [dry run] %s\n' "$*"; else "$@"; fi; }

dockerfile_for() { # image name -> "context|dockerfile"
  case "$1" in
    frontend) echo "$ROOT/frontend|$ROOT/frontend/Dockerfile" ;;
    *)        echo "$ROOT/backend|$ROOT/backend/docker/Dockerfile.$1" ;;
  esac
}

if [ -z "${DRY_RUN:-}" ]; then need aws "Install the AWS CLI and run 'aws configure'."; need docker "Install Docker Desktop."; fi
REGION="${AWS_REGION:-us-west-2}"; [ -n "${DRY_RUN:-}" ] || REGION="$(region)"
REGISTRY="$([ -n "${DRY_RUN:-}" ] && echo "123456789012.dkr.ecr.$REGION.amazonaws.com" || registry)"
VERSION="$(image_tag)"

case "${1:-}" in
  create)
    for name in "${IMAGES[@]}"; do
      if [ -z "${DRY_RUN:-}" ] && aws ecr describe-repositories --repository-names "p05-$name" --region "$REGION" > /dev/null 2>&1; then
        echo "repository p05-$name already exists"
      else
        run aws ecr create-repository --repository-name "p05-$name" --region "$REGION" \
          --image-scanning-configuration scanOnPush=true --tags Key=project,Value=handshake-lab Key=pair,Value=05 > /dev/null
        echo "created repository p05-$name"
      fi
    done
    ;;
  push)
    say "Logging in to $REGISTRY (a temporary token; nothing is stored in this repo)"
    if [ -n "${DRY_RUN:-}" ]; then echo "  [dry run] aws ecr get-login-password | docker login --username AWS --password-stdin $REGISTRY"
    else aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REGISTRY"; fi
    for name in "${IMAGES[@]}"; do
      IFS='|' read -r context file <<< "$(dockerfile_for "$name")"
      say "p05-$name:$VERSION"
      run docker build --platform linux/amd64 -t "$REGISTRY/p05-$name:$VERSION" -f "$file" "$context"
      run docker push "$REGISTRY/p05-$name:$VERSION"
    done
    say "Pushed 8 images tagged $VERSION. Deploy them with: TAG=$VERSION infra/deploy.sh"
    ;;
  list)
    for name in "${IMAGES[@]}"; do
      printf '%-14s ' "p05-$name"
      aws ecr describe-images --repository-name "p05-$name" --region "$REGION" --query 'sort_by(imageDetails,&imagePushedAt)[-1].[imageTags[0],imagePushedAt]' --output text 2> /dev/null || echo "(no repository or no images)"
    done
    ;;
  *) sed -n '2,10p' "$0"; exit 1 ;;
esac
