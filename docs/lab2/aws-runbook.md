# AWS runbook: deploy, prove, pause, restore

The exact sequence to put the system on AWS (Part 1.4 to 1.6), collect the evidence, and bring it back for the live demo.
Everything below uses scripts in `infra/` through `make` shortcuts. **You** run the commands that touch AWS (they use your own
login and cost money); nothing here asks you to share a key.

The files behind it: `infra/eksctl-cluster.yaml` (the cluster), `infra/ecr.sh` (images), `infra/deploy.sh` (apply + wait),
`infra/seed.sh`, `infra/evidence.sh`, `k8s/` (what runs), `.github/workflows/deploy.yml` (the same deploy from GitHub).

## 0. What it costs (approximate, check the AWS pricing page for your region)

| Running | About |
|---|---|
| EKS control plane | $0.10 per hour, always, while the cluster exists |
| 2 x m5.xlarge machines | about $0.19 per hour each |
| Network load balancer | about $0.02 per hour |
| EBS disks (about 30 GB) | about $2.50 per month |
| **Everything running** | **about $0.55 per hour, roughly $13 per day** |
| **Paused** (`make aws-pause`: machines off) | about $0.13 per hour (control plane + load balancer) |
| **Deleted** (`make aws-cluster-down`) | $0 (ECR images cost a few cents) |

So: create it, collect your evidence in one sitting, **pause or delete it**, and bring it back the day before the demo.
Your billing alarm (in the plan) should fire before this gets surprising.

## 1. One-time preparation

1. AWS account with MFA on the root user, a billing alarm, and an IAM user for each partner (see `docs/lab2/plan.md`, section 8).
2. Install the tools: `brew install awscli eksctl kubectl` (Docker Desktop must be running).
3. `aws configure` (your key stays on your laptop), then check it works:

   ```bash
   aws sts get-caller-identity
   ```
4. Choose the region and use it everywhere:

   ```bash
   export AWS_REGION=us-west-2
   ```
5. Optional but recommended: ask your instructor which Ollama model is allowed on AWS. The default is `qwen3:8b`, which is slow on
   CPU machines (see Troubleshooting). To change it, edit `OLLAMA_MODEL` in `k8s/base/config.yaml`.

## 2. Create the cluster (15 to 20 minutes)

```bash
make aws-cluster-up
```

It creates cluster `p05-handshake` with a node group `p05-ng` (2 x m5.xlarge) and the EBS disk driver (needed for MongoDB, Kafka and
Ollama to keep their data). **Done when:** it ends with `kubectl get nodes` showing 2 nodes `Ready`.

## 3. Build and push the images to ECR (10 to 20 minutes the first time)

```bash
TAG=v1 make aws-ecr
```

Creates one repository per image (`p05-student`, `p05-company`, `p05-job`, `p05-application`, `p05-event`, `p05-assistant`,
`p05-worker`, `p05-frontend`), builds each for the cluster's x86 machines (on an Apple-silicon Mac this is emulated, so it is slow
the first time), tags it `v1`, and pushes it. **Done when:** `infra/ecr.sh list` shows all eight with tag `v1`.

## 4. Deploy and wait (10 to 15 minutes, plus the model download)

```bash
TAG=v1 make aws-deploy
```

It checks the images exist, creates the MongoDB password as a Kubernetes Secret (a random one, straight into the cluster: no file),
applies `k8s/overlays/aws`, waits for MongoDB, Kafka, the topics, every Deployment, then prints:

```
READY:  http://<something>.elb.<region>.amazonaws.com     (API: .../api)
```

The first start also downloads the language model into its disk (the `p05-ollama-pull` job); everything else works meanwhile:
`kubectl logs -f -n p05-handshake job/p05-ollama-pull`.

## 5. Put data in, and prove it works

```bash
make aws-seed                      # asks first; fills the empty database with the seed data (SEED=5)
python3 scripts/smoke.py --base http://<the address above>/api --direct ""
```

**Done when:** the smoke test prints `SMOKE TEST PASSED` (one real request through every service, the workers and the assistant).
Open the address in a browser and log in with a seeded account (the password is `Password123!`).

## 6. The Kafka failure cases on the cluster

```bash
make aws-failures
```

Runs the same three cases as locally (duplicate event, worker killed between the write and the commit, poison message) against the
cluster, with real pod kills. The transcript is saved to `docs/lab2/evidence/kafka_failures_k8s.txt`. It scales the application worker
to one copy for the demo and back to two afterwards.

## 7. Collect the evidence (Part 1.6)

```bash
make aws-evidence
```

Writes numbered text files to `docs/lab2/evidence/aws/<time>/` (ECR repositories and images, the cluster, the namespace, pods,
services, the endpoint, **one end-to-end request with request and response**, how services find each other, Kafka topics and lag).
It never prints a secret and masks your account id. Then take these **screenshots** (the lab wants the `p05` names visible, and keys,
passwords and tokens hidden):

| # | Screenshot | Lab requirement |
|---|---|---|
| 1 | AWS console > ECR > Repositories showing the `p05-*` repositories, then one repository's images with the tag | ECR repositories and pushed images |
| 2 | AWS console > EKS > `p05-handshake` (status Active) and its node group `p05-ng` | the EKS cluster |
| 3 | `kubectl get ns \| grep p05` | the p05 namespace |
| 4 | `kubectl get pods -n p05-handshake` (all Running) | running pods |
| 5 | `kubectl get svc -n p05-handshake` (the `p05-frontend` LoadBalancer with its EXTERNAL-IP) | Kubernetes services and the LoadBalancer endpoint |
| 6 | The site in the browser at that address, and the end-to-end request and response from `07-end-to-end.txt` | the successful end-to-end request |
| 7 | `make aws-failures` output, and `kubectl get pods -w` while a worker restarts | Kafka flows and failures |
| 8 | `kubectl scale deployment p05-job-svc -n p05-handshake --replicas=4` then `kubectl get pods -n p05-handshake` | how services scale |
| 9 | Redux DevTools and the safety tests (later phases) | the rest of the submission list |

For the report's explanation of **how the services communicate and scale**, use `docs/lab2/kubernetes.md` (every Service is a DNS name;
the gateway routes `/api/...` to the owning service; each Deployment has several copies behind one Service; Kafka partitions let up
to three workers share a topic).

## 8. Stop paying: pause, resume, delete

| Command | What it does | Data |
|---|---|---|
| `make aws-pause` | node group to 0 machines | **kept** (EBS disks stay) |
| `make aws-resume` | node group back to 2; pods restart by themselves | kept |
| `make aws-cluster-down` | deletes the cluster (asks you to type its name) | **lost**; ECR images stay |

## 9. Before the live demo and viva

The lab says you must be able to bring the application back up, make it accessible, run the workflows, and explain and modify the code.

1. **Rehearse the cold restore at least twice**, the last time the day before, and time it. If you only paused: `make aws-resume`,
   wait for the pods (`kubectl get pods -n p05-handshake -w`), done in about 5 minutes. If you deleted:
   `make aws-cluster-up` (20 min), `TAG=v1 make aws-deploy` (the images are still in ECR, so no rebuild; 10 min), `make aws-seed`.
2. Keep the same `TAG` you tested. Write down the address after each restore: a new cluster means a new load balancer name.
3. Have these ready in separate terminal tabs: `kubectl get pods -n p05-handshake -w`, `docker`/`kubectl logs -f` for a worker, and
   `make aws-failures`.
4. Both partners should be able to answer from `docs/lab2/explained.md` and `docs/lab2/kubernetes.md`, and to change something small
   live (see the "if the grader asks you to change" table), rebuild with `TAG=v2 make aws-ecr`, and redeploy with `TAG=v2 make aws-deploy`.

## 10. Deploying from GitHub instead (optional, the CD part)

`.github/workflows/deploy.yml` does steps 3 and 4 from GitHub Actions, with no AWS keys stored anywhere (GitHub proves its identity to
AWS with OIDC). One-time setup, **after the cluster exists**:

```bash
infra/github-oidc.sh        # you run it with your own AWS login; it shows what it will create and asks first
```

It prints two values: set them as repository **variables** `AWS_REGION` and `AWS_DEPLOY_ROLE_ARN` on GitHub (Settings > Secrets and
variables > Actions > Variables), and create an environment named `aws` (Settings > Environments) with yourself as a required reviewer.
Then Actions > "Deploy to AWS" > Run workflow. The role can only be used by this repository's `aws` environment, and can only push to
`p05-*` repositories and reach this one cluster.

## Troubleshooting

On a first start the worker logs show lines like `waiting for MongoDB`, `waiting for Kafka` and `waiting for Kafka topics to be created`. That is normal (they wait for their dependencies instead of crashing); pods should show 0 restarts.


| What you see | Likely cause and fix |
|---|---|
| Pods stay `Pending`, `kubectl describe pod` says `Insufficient memory` | The machines are too small or too few. Use `make aws-resume` (2 nodes) or raise `desiredCapacity` in `infra/eksctl-cluster.yaml`; Ollama alone asks for 8 GB |
| A `PersistentVolumeClaim` stays `Pending` | The EBS disk driver is missing. `kubectl get pods -n kube-system \| grep ebs` should show it running; the cluster file installs it |
| `ImagePullBackOff` or `ErrImagePull` | The tag is not in ECR (`infra/ecr.sh list`), or you deployed with a different `TAG` than you pushed |
| `exec format error` in a pod's log | The image was built for the wrong CPU. `infra/ecr.sh` builds `linux/amd64`, matching m5 machines; if you changed the node type to Graviton (m6g), build `linux/arm64` |
| `502`/`504` from the load balancer | A service pod is not ready yet (`kubectl get pods`), or the gateway cannot resolve a name: check `P05_DNS_SUFFIX` and `NGINX_RESOLVER` in `k8s/base/frontend.yaml` |
| The load balancer name does not resolve for a few minutes | Normal for a new load balancer; `deploy.sh` waits for it |
| MongoDB `Authentication failed` after a redeploy | The Secret was recreated with a different password than the one the existing database disk was created with. Keep the Secret (the script does) or delete the Mongo disk too |
| The assistant is very slow or times out | `qwen3:8b` on CPU machines can take minutes per answer. Ask the instructor about a GPU node or a smaller model; the gateway allows 180 s |
| `eksctl` fails creating the cluster with a quota error | New accounts have low vCPU limits. Request an increase for "Running On-Demand Standard instances" in Service Quotas (can take a day) |
| `make aws-failures` cannot reach MongoDB | It uses `kubectl port-forward` to port 27018; make sure nothing else uses that port |
