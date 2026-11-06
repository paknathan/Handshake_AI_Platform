#!/usr/bin/env bash
# Deploy the whole system to the EKS cluster and wait until it is healthy.
#
#   AWS_REGION=us-west-2 TAG=v1 infra/deploy.sh        # TAG = the version you pushed with infra/ecr.sh (default: the git commit)
#   DRY_RUN=1 infra/deploy.sh                          # only render the manifests and check them; needs kubectl, not AWS
#
# What it does: points kubectl at the cluster, makes sure the namespace and the MongoDB password Secret exist (creating the
# Secret from MONGO_PASSWORD, or a random one, straight into the cluster: no file, no git), checks the images are in ECR,
# applies k8s/overlays/aws with your account's registry and the version filled in, waits for everything, prints the address.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
ROOT="$(repo_root)"
VERSION="$(image_tag)"

# The manifests name their images ECR_REGISTRY/p05-<name>:IMAGE_TAG; this fills in the real registry and version.
render() { kubectl kustomize "$ROOT/k8s/overlays/aws" | sed -e "s#ECR_REGISTRY#$1#g" -e "s#IMAGE_TAG#$2#g"; }

if [ -n "${DRY_RUN:-}" ]; then
  need kubectl "Install it with: brew install kubectl"
  OUT="$(render "123456789012.dkr.ecr.us-west-2.amazonaws.com" "$VERSION")"
  echo "$OUT" | grep -q -E "ECR_REGISTRY|IMAGE_TAG" && fail "placeholders were left in the rendered manifests"
  say "Dry run: the AWS manifests render cleanly ($(echo "$OUT" | grep -c '^kind:') objects). Images that would be used:"
  echo "$OUT" | grep "image:" | sed 's/^ *image: //' | sort -u | grep p05-
  exit 0
fi

need aws "Install the AWS CLI and run 'aws configure'."
need kubectl "Install it with: brew install kubectl"
REGION="$(region)"; REGISTRY="$(registry)"

say "Connecting kubectl to cluster $CLUSTER ($REGION)"
aws eks update-kubeconfig --name "$CLUSTER" --region "$REGION" > /dev/null
kubectl get nodes

say "Checking that version $VERSION is in ECR for all ${#IMAGES[@]} images"
for name in "${IMAGES[@]}"; do
  aws ecr describe-images --repository-name "p05-$name" --image-ids imageTag="$VERSION" --region "$REGION" > /dev/null 2>&1 \
    || fail "p05-$name:$VERSION is not in ECR. Run: TAG=$VERSION infra/ecr.sh push"
done

say "Namespace and the MongoDB password Secret"
kubectl apply -f "$ROOT/k8s/base/namespace.yaml"
if kubectl get secret p05-secrets -n "$NAMESPACE" > /dev/null 2>&1; then
  echo "Secret p05-secrets already exists: keeping it (the database on the disk was created with this password)."
else
  PASSWORD="${MONGO_PASSWORD:-$(openssl rand -hex 16)}"
  kubectl create secret generic p05-secrets -n "$NAMESPACE" --from-literal=MONGO_PASSWORD="$PASSWORD" > /dev/null
  echo "Created Secret p05-secrets. To read the password if you need it:"
  echo "  kubectl get secret p05-secrets -n $NAMESPACE -o jsonpath='{.data.MONGO_PASSWORD}' | base64 -d"
fi

say "Applying k8s/overlays/aws (images $REGISTRY/p05-*:$VERSION)"
render "$REGISTRY" "$VERSION" | kubectl apply -f -

say "Waiting for the database, Kafka and the topics"
kubectl rollout status statefulset/p05-mongo -n "$NAMESPACE" --timeout=600s
kubectl rollout status statefulset/p05-kafka -n "$NAMESPACE" --timeout=600s
kubectl wait --for=condition=complete job/p05-kafka-init -n "$NAMESPACE" --timeout=300s || echo "(topic job not complete yet; it retries by itself: kubectl logs -n $NAMESPACE job/p05-kafka-init)"

say "Waiting for the services, workers and the website"
for deployment in $(kubectl get deployments -n "$NAMESPACE" -o name | grep -v ollama); do
  kubectl rollout status "$deployment" -n "$NAMESPACE" --timeout=600s
done

say "The language model (Ollama): the first start downloads the model, which can take many minutes"
kubectl rollout status deployment/p05-ollama -n "$NAMESPACE" --timeout=900s || true
kubectl wait --for=condition=complete job/p05-ollama-pull -n "$NAMESPACE" --timeout=1800s \
  || echo "(model still downloading: watch it with  kubectl logs -f -n $NAMESPACE job/p05-ollama-pull ; everything else works meanwhile)"

say "The public address (an AWS load balancer; its name can take a minute or two to appear)"
HOST=""
for _ in $(seq 1 60); do
  HOST="$(kubectl get svc p05-frontend -n "$NAMESPACE" -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2> /dev/null || true)"
  [ -n "$HOST" ] && break
  sleep 5
done
[ -n "$HOST" ] || fail "no load balancer address yet; check: kubectl get svc p05-frontend -n $NAMESPACE"
echo "Waiting for $HOST to answer (new load balancer names take a few minutes to start working)..."
for _ in $(seq 1 60); do
  [ "$(curl -s -o /dev/null -w '%{http_code}' "http://$HOST/health" || true)" = "200" ] && break
  sleep 5
done
say "READY:  http://$HOST     (API: http://$HOST/api)"
echo "Check it end to end:  python3 scripts/smoke.py --base http://$HOST/api --direct ''"
