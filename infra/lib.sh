# Shared helpers for the infra scripts (sourced, not run). Nothing here prints a secret.

CLUSTER="${P05_CLUSTER:-p05-handshake}"
NAMESPACE="p05-handshake"
NODEGROUP="p05-ng"
IMAGES=(student company job application event assistant worker frontend)   # each becomes ECR repository p05-<name>

say()  { printf '\n\033[1m== %s\033[0m\n' "$*"; }
fail() { printf '\033[31mERROR:\033[0m %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" > /dev/null 2>&1 || fail "'$1' is not installed. $2"; }

repo_root() { cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd; }

# AWS_REGION: from the environment, else from your AWS profile.
region() {
  local r="${AWS_REGION:-${AWS_DEFAULT_REGION:-$(aws configure get region 2> /dev/null || true)}}"
  [ -n "$r" ] || fail "Set AWS_REGION (for example: export AWS_REGION=us-west-2)."
  printf '%s' "$r"
}

# Your 12-digit AWS account id, from the credentials you configured with `aws configure`.
account_id() { aws sts get-caller-identity --query Account --output text 2> /dev/null || fail "AWS credentials are not working. Run: aws configure, then: aws sts get-caller-identity"; }

# Show an account id with its first 8 digits hidden (what goes on screen or into evidence).
masked_account() { printf '********%s' "${1:8}"; }

registry() { printf '%s.dkr.ecr.%s.amazonaws.com' "$(account_id)" "$(region)"; }

# The version to tag images with: TAG from the environment, else the short git commit.
image_tag() { printf '%s' "${TAG:-$(git -C "$(repo_root)" rev-parse --short HEAD)}"; }
