#!/usr/bin/env bash
# Collect the text evidence for the report (Part 1.6) from the running AWS deployment into docs/lab2/evidence/aws/<time>/.
# It never prints secrets, and masks your AWS account id. You still take the SCREENSHOTS yourself (the list is printed at the end).
#
#   AWS_REGION=us-west-2 infra/evidence.sh
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need aws "Install the AWS CLI."; need kubectl "Install kubectl."
ROOT="$(repo_root)"; REGION="$(region)"
OUT="$ROOT/docs/lab2/evidence/aws/$(date +%Y%m%d-%H%M%S)"; mkdir -p "$OUT"
ACCOUNT="$(account_id)"
mask() { sed -e "s/$ACCOUNT/************/g"; }          # hide the account id in everything we save
section() { printf '$ %s\n' "$*"; "$@" 2>&1 || true; echo; }
aws eks update-kubeconfig --name "$CLUSTER" --region "$REGION" > /dev/null

{ echo "# ECR repositories and the images pushed to them"; echo
  section aws ecr describe-repositories --region "$REGION" --query 'repositories[?starts_with(repositoryName,`p05-`)].{repository:repositoryName,uri:repositoryUri,scanOnPush:imageScanningConfiguration.scanOnPush}' --output table
  for name in "${IMAGES[@]}"; do
    section aws ecr describe-images --region "$REGION" --repository-name "p05-$name" --query 'sort_by(imageDetails,&imagePushedAt)[].{tag:imageTags[0],pushed:imagePushedAt,sizeMB:imageSizeInBytes}' --output table
  done; } | mask > "$OUT/01-ecr.txt"

{ echo "# The EKS cluster"; echo
  section aws eks describe-cluster --name "$CLUSTER" --region "$REGION" --query 'cluster.{name:name,status:status,version:version,created:createdAt}' --output table
  section kubectl get nodes -o wide; } | mask > "$OUT/02-eks-cluster.txt"

{ echo "# The p05 namespace"; echo
  section kubectl get namespace "$NAMESPACE" --show-labels; } | mask > "$OUT/03-namespace.txt"

{ echo "# Running pods (all should be Running / Completed)"; echo
  section kubectl get pods -n "$NAMESPACE" -o wide; } | mask > "$OUT/04-pods.txt"

{ echo "# Services, deployments (replicas = scaling), stateful sets, disks, jobs"; echo
  section kubectl get svc -n "$NAMESPACE" -o wide
  section kubectl get deployments,statefulsets -n "$NAMESPACE"
  section kubectl get pvc -n "$NAMESPACE"
  section kubectl get jobs -n "$NAMESPACE"; } | mask > "$OUT/05-services.txt"

HOST="$(kubectl get svc p05-frontend -n "$NAMESPACE" -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2> /dev/null || true)"
{ echo "# The public endpoint (AWS load balancer in front of the p05-frontend Service)"; echo
  section kubectl get svc p05-frontend -n "$NAMESPACE"; echo "URL: http://$HOST"; } | mask > "$OUT/06-endpoint.txt"

{ echo "# One end-to-end request through the deployed application (request and response)"; echo
  TAGX="$(date +%s)"; JAR="$(mktemp)"
  echo '$ curl -i -X POST http://'"$HOST"'/api/auth/student/signup -d {"name":"Evidence '"$TAGX"'", ...}'
  curl -s -i -c "$JAR" -X POST "http://$HOST/api/auth/student/signup" -H 'content-type: application/json' \
    -d "{\"name\":\"Evidence $TAGX\",\"email\":\"evidence.$TAGX@example.com\",\"password\":\"Password123!\"}" | sed -E 's/(p05_session=)[^;]+/\1<hidden>/'
  echo; echo; echo '$ curl -i http://'"$HOST"'/api/jobs?limit=2   (logged in with the cookie above)'
  { curl -s -i -b "$JAR" "http://$HOST/api/jobs?limit=2" | head -c 1500; } || true; echo; echo
  echo '$ python3 scripts/smoke.py --base http://'"$HOST"'/api --direct ""'
  # A failing check must not stop the evidence run: the result (and any FAIL line) is part of the evidence.
  { python3 "$ROOT/scripts/smoke.py" --base "http://$HOST/api" --direct "" 2>&1 | tail -45; } || true; rm -f "$JAR"; } | mask > "$OUT/07-end-to-end.txt"

{ echo "# How the services communicate (Kubernetes service discovery)"; echo
  echo "Every Service is a DNS name inside the cluster. The gateway (nginx) forwards /api/<path> to the owning service by name:"; echo
  section kubectl exec -n "$NAMESPACE" deploy/p05-frontend -- sh -c "grep -E 'resolver|p05-[a-z]+-svc' /etc/nginx/conf.d/default.conf | head -22"
  echo "The assistant reaches the job, event and student services over HTTP (its /health reports it):"
  section kubectl exec -n "$NAMESPACE" deploy/p05-assistant-svc -- python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:9059/health').read().decode())"
  section kubectl get endpoints -n "$NAMESPACE"; } | mask > "$OUT/08-service-communication.txt"

{ echo "# Kafka inside the cluster: topics, and how far each worker has read (LAG 0 = caught up)"; echo
  section kubectl exec -n "$NAMESPACE" p05-kafka-0 -- /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe
  section kubectl exec -n "$NAMESPACE" p05-kafka-0 -- /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --all-groups; } | mask > "$OUT/09-kafka.txt"

say "Saved to ${OUT#"$ROOT/"}:"; ls -1 "$OUT"
cat <<LIST

Screenshots to take yourself (the lab wants the p05 names visible; hide keys and passwords):
  1. AWS console > ECR > Repositories: the p05-* repositories, then one repository's images with its tag
  2. AWS console > EKS > Clusters > p05-handshake (status Active) and its node group p05-ng
  3. Terminal: kubectl get ns | grep p05
  4. Terminal: kubectl get pods -n $NAMESPACE        (all Running)
  5. Terminal: kubectl get svc -n $NAMESPACE         (the p05-frontend LoadBalancer's EXTERNAL-IP)
  6. Browser: http://$HOST   (the site, logged in)   and the end-to-end request in 07-end-to-end.txt
  7. Terminal: the Kafka failure demo (make aws-failures) and kubectl get pods -w while a worker restarts
  8. Terminal: kubectl scale deployment p05-job-svc -n $NAMESPACE --replicas=4  then  kubectl get pods  (scaling)
LIST
