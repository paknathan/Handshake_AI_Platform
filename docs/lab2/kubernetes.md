# Kubernetes, explained (Lab 2, Part 1.3)

What the files in `k8s/` do and why, in plain language, for the report and the viva. The deploy steps are in `docs/lab2/aws-runbook.md`.

## The idea in one paragraph

Docker Compose runs the containers on one machine. Kubernetes runs them on a **cluster** of machines and keeps them running: you
describe the system you want in YAML ("2 copies of the job service, each with this much memory, reachable by the name `p05-job-svc`"),
and Kubernetes makes that true and keeps it true: if a pod dies it starts another, if you ask for 4 copies it starts 2 more.
The picture is `docs/lab2/diagrams/system-architecture-aws.png`.

## The objects we use, and why

| Object | What it is | Where |
|---|---|---|
| **Namespace** `p05-handshake` | A folder that holds everything for this lab, named with the pair prefix | `k8s/base/namespace.yaml` |
| **Deployment** | "Keep N identical copies (pods) of this container running." Used for the six services, the four workers, the gateway and Ollama | `k8s/base/services/*.yaml`, `workers.yaml`, `frontend.yaml`, `ollama.yaml` |
| **StatefulSet** | Like a Deployment, but each pod keeps the same name and **its own disk** when it restarts. Used for MongoDB and Kafka, which must not lose their data | `mongo.yaml`, `kafka.yaml` |
| **Job** | Run something once and finish: create the Kafka topics, download the language model | `kafka.yaml`, `ollama.yaml` |
| **Service** | A stable name and address in front of a set of pods. Pods come and go and change IP; the Service name does not, and it spreads requests over the healthy pods | one per Deployment/StatefulSet |
| **ConfigMap** `p05-config` | Settings shared by all pods (database host, Kafka address, the other services' URLs). No secrets | `k8s/base/config.yaml` |
| **Secret** `p05-secrets` | The one secret: the MongoDB password. **Never written in a file**; created with `kubectl` (see below) | `k8s/secrets.example.yaml` is only a template |
| **PersistentVolumeClaim** | "I need a 5 GB disk." On AWS it becomes an EBS volume | StatefulSet templates, `ollama.yaml` |
| **Kustomize** base + overlays | One description of the system (`base`), and small overlays that change only what differs: `local` (a laptop) and `aws` (ECR images, EBS disks, a public load balancer) | `k8s/overlays/` |

## How the services find and talk to each other (service discovery)

Every Service is a **DNS name inside the cluster**. That is the whole mechanism:

- The gateway (nginx, `p05-frontend`) receives `/api/jobs/7/apply` and forwards it to `p05-application-svc.p05-handshake.svc.cluster.local:9057`.
  It asks the cluster's DNS again on every request (`resolver`), so a replaced pod is found automatically.
- Every service finds the database as `p05-mongo` and Kafka as `p05-kafka:9092` from the ConfigMap.
- The assistant calls `http://p05-job-svc:9056`, `http://p05-event-svc:9058` and `http://p05-student-svc:9054` over HTTP, forwarding the
  student's login, so each service checks for itself who is asking.
- Only one thing is public: the gateway's Service is of type `LoadBalancer`, which makes AWS create a load balancer with a public
  address. MongoDB, Kafka and every service have no public address.

## How it scales

- **The six services and the gateway run 2 copies each** (`replicas: 2`). The Service sends each request to one of the copies. Scale
  by hand with `kubectl scale deployment p05-job-svc -n p05-handshake --replicas=4`, and watch `kubectl get pods`.
- **They can run several copies because they keep no state of their own**: logins are in MongoDB (sessions), chat history is in MongoDB,
  files are in MongoDB (GridFS), and events wait in Kafka.
- **The workers scale through Kafka.** Each topic has 3 partitions, and workers with the same name share them: the application worker
  runs 2 copies, and if one dies Kafka hands its partitions to the other. Up to 3 copies can work at once on one topic.
- **Requests and limits** (`resources:` on every container) tell Kubernetes how much CPU and memory each pod needs (to place it on a
  machine with room) and the most it may use (so one pod cannot starve the rest).

## How it keeps itself healthy

- A **readiness probe** (`/health`) decides when a pod may receive traffic; a **liveness probe** restarts a pod that stops answering.
  Workers have no web port, so they touch a heartbeat file and the probe checks it is fresh.
- **A cold start needs no restarts.** Kubernetes starts every pod at once, so a service can come up before MongoDB, and a worker before Kafka
  and its topics. Services and workers therefore *wait*: `core/db.py::wait_ready` waits for MongoDB, and `messaging/consumer.py::wait_for_topics`
  waits for Kafka and every topic the worker reads (a consumer that subscribes to a topic before it exists would otherwise not notice it for
  minutes). The worker's first log lines show it ("waiting for MongoDB", "waiting for Kafka topics to be created", then "started").
- **No request is dropped when a pod is replaced.** Each web pod has a `preStop` hook that sleeps 5 seconds: Kubernetes starts removing a stopping
  pod from the Service a moment *after* it starts shutting it down, so the pod keeps serving for a few seconds. Tested by deleting one of three
  job-service pods while firing 100 requests at the gateway, three times: 0 of 300 requests failed (without the hook, 1 in 20 did).
- A **rolling update** (change the image tag and `kubectl apply`) starts new pods and removes old ones gradually, so the site stays up.
- If a pod is deleted or crashes, its Deployment starts a replacement. That is what the Kafka failure demo shows on the cluster:
  `kubectl delete pod` on a worker, and the message is still handled once.

## Secrets and configuration without putting anything in Git

- **Settings** are in the ConfigMap and are injected as environment variables (`envFrom`).
- **The password** is injected with `secretKeyRef` from `p05-secrets`, which exists only in the cluster. `infra/deploy.sh` creates it with
  `kubectl create secret` from your `MONGO_PASSWORD` or a random one. A test (`tests/test_kubernetes.py`) fails if any rendered file
  contains a Secret, a password-like environment value, or a Secret file that is not a placeholder.
- **AWS keys** are never in the cluster or the repo. ECR login uses a temporary token; CI/CD uses OIDC.

## What was tested where

| Tested | How |
|---|---|
| The manifests render, follow the lab's rules, agree with the code | `backend/tests/test_kubernetes.py` and `kubeconform` in CI |
| The whole system runs on Kubernetes | Deployed from nothing on a local `kind` cluster: 14 pods Running with 0 restarts; the smoke test passed through the gateway; the assistant reached the other services; `infra/seed.sh` seeded the cluster's database; the three Kafka failure cases passed with real pod kills (`scripts/kafka_failures.py --k8s`); scaling a service to 3 copies worked |
| **Not testable without AWS** | EKS cluster creation, ECR push and image pull, EBS disks (the local cluster used its own storage), the AWS load balancer, the GitHub OIDC role, and the node sizing. These are exactly what `docs/lab2/aws-runbook.md` walks you through, with a troubleshooting table for the likely problems |

## What the tests guarantee (`backend/tests/test_kubernetes.py`, and `kubeconform` in CI)

Every resource is named `p05-…` and in namespace `p05-handshake`; no Secret and no password in any rendered file; every container
declares CPU and memory requests and limits; the user-facing services run at least 2 copies; every service has readiness and liveness
probes and runs as a non-root user; the gateway, ConfigMap and Dockerfiles agree on service names and ports; the topic Job creates exactly
the topics the code uses; only the website is public; the whole system fits on two 16 GB machines.

## Likely viva questions

- **Why a StatefulSet for MongoDB and Kafka but a Deployment for the services?** They need their own disk that follows them when they
  restart; the services keep nothing locally.
- **What happens if a service pod dies?** Its Deployment starts a replacement; meanwhile the Service sends traffic to the other copy.
- **How does the gateway know where the job service is?** By its Service name, resolved by the cluster's DNS on every request.
- **Why is the MongoDB password not in the YAML?** It would end up in Git. It is a Secret created with `kubectl` and read by `secretKeyRef`.
- **How would you update the application with no downtime?** Push new images with a new tag, change the tag, `kubectl apply`: a rolling update.
- **How do you scale?** `kubectl scale`, or change `replicas`; stateless services and Kafka partitions make that safe.
- **Why is Kafka not reachable from the internet?** It has no login, so it is only exposed inside the cluster; users only reach the gateway.
