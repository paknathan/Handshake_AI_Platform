#!/usr/bin/env bash
# ONE-TIME setup so GitHub Actions can deploy to AWS without any stored keys (OIDC). YOU run this, with your own AWS login
# (an administrator): it creates IAM things in your account. It prints everything it is about to do and asks first.
#
#   AWS_REGION=us-west-2 infra/github-oidc.sh
#   GITHUB_REPO=owner/name infra/github-oidc.sh        # default: the repo this folder is a clone of
#   DRY_RUN=1 infra/github-oidc.sh                     # only show the policies it would create
#
# Creates: the GitHub identity provider (if missing); the role p05-github-deploy that only THIS repo's "aws" environment can
# use, allowed to push to the p05-* ECR repositories and to reach the cluster; and the cluster access entry for that role.
# Afterwards set two repository variables on GitHub (it prints the values): AWS_REGION and AWS_DEPLOY_ROLE_ARN.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
ROOT="$(repo_root)"
ROLE="p05-github-deploy"
REPO="${GITHUB_REPO:-$(git -C "$ROOT" remote get-url origin | sed -E 's#(git@github.com:|https://github.com/)##; s#\.git$##')}"
PROVIDER_HOST="token.actions.githubusercontent.com"

if [ -n "${DRY_RUN:-}" ]; then ACCOUNT="123456789012"; REGION="${AWS_REGION:-us-west-2}"
else need aws "Install the AWS CLI and run 'aws configure'."; ACCOUNT="$(account_id)"; REGION="$(region)"; fi

TRUST="{
  \"Version\": \"2012-10-17\",
  \"Statement\": [{
    \"Effect\": \"Allow\",
    \"Principal\": {\"Federated\": \"arn:aws:iam::$ACCOUNT:oidc-provider/$PROVIDER_HOST\"},
    \"Action\": \"sts:AssumeRoleWithWebIdentity\",
    \"Condition\": {
      \"StringEquals\": {\"$PROVIDER_HOST:aud\": \"sts.amazonaws.com\"},
      \"StringLike\": {\"$PROVIDER_HOST:sub\": \"repo:$REPO:environment:aws\"}
    }
  }]
}"
POLICY="{
  \"Version\": \"2012-10-17\",
  \"Statement\": [
    {\"Effect\": \"Allow\", \"Action\": \"ecr:GetAuthorizationToken\", \"Resource\": \"*\"},
    {\"Effect\": \"Allow\",
     \"Action\": [\"ecr:CreateRepository\", \"ecr:DescribeRepositories\", \"ecr:DescribeImages\", \"ecr:TagResource\", \"ecr:BatchCheckLayerAvailability\",
                \"ecr:InitiateLayerUpload\", \"ecr:UploadLayerPart\", \"ecr:CompleteLayerUpload\", \"ecr:PutImage\", \"ecr:BatchGetImage\", \"ecr:GetDownloadUrlForLayer\"],
     \"Resource\": \"arn:aws:ecr:$REGION:$ACCOUNT:repository/p05-*\"},
    {\"Effect\": \"Allow\", \"Action\": \"eks:DescribeCluster\", \"Resource\": \"arn:aws:eks:$REGION:$ACCOUNT:cluster/$CLUSTER\"}
  ]
}"
for doc in "$TRUST" "$POLICY"; do echo "$doc" | python3 -c 'import json,sys; json.load(sys.stdin)' || fail "generated policy is not valid JSON"; done

say "This will create, in account $(masked_account "$ACCOUNT") (masked) region $REGION:"
echo "  - identity provider $PROVIDER_HOST (if it does not exist)"
echo "  - role $ROLE, assumable only by GitHub repo $REPO, environment 'aws'"
echo "  - a policy: push to ECR p05-* repositories, describe cluster $CLUSTER"
echo "  - an EKS access entry giving that role cluster-admin on $CLUSTER (the cluster must already exist)"
if [ -n "${DRY_RUN:-}" ]; then echo; echo "Trust policy:"; echo "$TRUST"; echo; echo "Permissions policy:"; echo "$POLICY"; exit 0; fi
read -r -p "Continue? [y/N] " go; [ "$go" = "y" ] || fail "Cancelled, nothing was created."

PROVIDER_ARN="arn:aws:iam::$ACCOUNT:oidc-provider/$PROVIDER_HOST"
aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$PROVIDER_ARN" > /dev/null 2>&1 \
  || aws iam create-open-id-connect-provider --url "https://$PROVIDER_HOST" --client-id-list sts.amazonaws.com \
       --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1 > /dev/null
aws iam get-role --role-name "$ROLE" > /dev/null 2>&1 \
  && aws iam update-assume-role-policy --role-name "$ROLE" --policy-document "$TRUST" \
  || aws iam create-role --role-name "$ROLE" --assume-role-policy-document "$TRUST" --tags Key=project,Value=handshake-lab > /dev/null
aws iam put-role-policy --role-name "$ROLE" --policy-name p05-deploy --policy-document "$POLICY"
ROLE_ARN="arn:aws:iam::$ACCOUNT:role/$ROLE"
aws eks create-access-entry --cluster-name "$CLUSTER" --region "$REGION" --principal-arn "$ROLE_ARN" > /dev/null 2>&1 || echo "(access entry already exists)"
aws eks associate-access-policy --cluster-name "$CLUSTER" --region "$REGION" --principal-arn "$ROLE_ARN" \
  --policy-arn arn:aws:eks::aws:cluster-access-policy/AmazonEKSClusterAdminPolicy --access-scope type=cluster > /dev/null

say "Done. Now set these two repository VARIABLES on GitHub (Settings > Secrets and variables > Actions > Variables):"
echo "  AWS_REGION          = $REGION"
echo "  AWS_DEPLOY_ROLE_ARN = $ROLE_ARN"
echo "and create an environment named 'aws' (Settings > Environments) with yourself as a required reviewer."
