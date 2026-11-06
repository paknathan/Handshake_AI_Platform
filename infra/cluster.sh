#!/usr/bin/env bash
# Create, pause, resume, check and delete the EKS cluster.   Costs money while it runs: pause or delete it when you stop.
#
#   AWS_REGION=us-west-2 infra/cluster.sh up       # create the cluster (takes about 15-20 minutes)
#   infra/cluster.sh status                        # is it there? are the nodes ready?
#   infra/cluster.sh pause                         # scale the nodes to 0: no machine charges (the control plane still bills a little)
#   infra/cluster.sh resume                        # scale back to 2 nodes
#   infra/cluster.sh down                          # delete the cluster and everything in it (asks first)
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need aws "Install the AWS CLI and run 'aws configure'."
need eksctl "Install it with: brew install eksctl"
need kubectl "Install it with: brew install kubectl"
ROOT="$(repo_root)"

case "${1:-}" in
  up)
    REGION="$(region)"
    say "Account $(masked_account "$(account_id)") (masked), region $REGION: creating cluster $CLUSTER"
    CONFIG="$(mktemp -d)/cluster.yaml"
    sed "s/__REGION__/$REGION/" "$ROOT/infra/eksctl-cluster.yaml" > "$CONFIG"   # the region is the only thing filled in
    eksctl create cluster -f "$CONFIG"
    say "Done. kubectl now points at $CLUSTER:"; kubectl get nodes
    ;;
  status)
    eksctl get cluster --name "$CLUSTER" --region "$(region)"
    aws eks update-kubeconfig --name "$CLUSTER" --region "$(region)" > /dev/null
    kubectl get nodes -o wide
    ;;
  pause)
    say "Scaling the node group to 0 (the data on the EBS disks is kept)"
    eksctl scale nodegroup --cluster "$CLUSTER" --region "$(region)" --name "$NODEGROUP" --nodes 0 --nodes-min 0
    ;;
  resume)
    say "Scaling the node group back to 2 nodes"
    eksctl scale nodegroup --cluster "$CLUSTER" --region "$(region)" --name "$NODEGROUP" --nodes 2 --nodes-min 0 --nodes-max 3
    aws eks update-kubeconfig --name "$CLUSTER" --region "$(region)" > /dev/null
    kubectl wait --for=condition=Ready nodes --all --timeout=600s
    kubectl get nodes
    ;;
  down)
    read -r -p "Delete cluster $CLUSTER in $(region) and everything in it (including the data disks)? Type the cluster name to confirm: " answer
    [ "$answer" = "$CLUSTER" ] || fail "Not confirmed, nothing deleted."
    eksctl delete cluster --name "$CLUSTER" --region "$(region)" --wait
    ;;
  *) sed -n '2,9p' "$0"; exit 1 ;;
esac
