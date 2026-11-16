# Performance testing with JMeter (Lab 2, Part 5)

**What was run.** The authoritative run is against the real AWS deployment (EKS, 3 `m5.xlarge` nodes, through the `p05-frontend` LoadBalancer), on 15 Nov 2026, per the course's instruction that Part 5 be measured on AWS rather than a laptop. An earlier local run (12 Nov 2026, against Docker Compose) is kept at the bottom of this document for comparison, since it is what first showed the assistant bottleneck and the apply/date bug below.

- **Data:** the load data set (`make seed-load` / `make aws-seed ARGS="--scale load --reset"`): 1,000 students, 2,000 jobs, 10,000 applications, 300 events.
- **Users:** each JMeter user is a different seeded student. It logs in once (`setup_login`, not counted), then sends its requests back to back with no think time.
- **Request counts:** 5 per user for the CRUD plans, 2 for the assistant. Ramp-up is 10 s.
- **Errors:** any status other than the expected one counts as an error. For the assistant, a timeout reply counts too.
- **Machine (AWS run):** JMeter runs on the laptop; everything under test (13 containers plus Ollama/qwen3:8b) runs on the EKS cluster, so the load generator no longer competes with the system under test for CPU — unlike the local run.

How to run it is in `jmeter/README.md`. Every number below is in `jmeter/results/summary.md`, which `analyze.py` builds from the `.jtl` files.

**What the AWS summary does not measure.** `jmeter/run.sh` samples CPU (`docker stats`) and Kafka consumer lag (`docker exec p05-kafka`) on the *local* Docker stack. During the AWS run those samplers watched the idle laptop stack, not the cluster, so `jmeter/results/summary.md` was regenerated with `analyze.py --remote`, which leaves those lines out. Evidence about the cluster during the AWS run comes from `kubectl` (pod restarts, `describe pod`, the gateway's `cpu.stat`), described below. Worker lag was measured only in the local run.

**Two ways to read the results.** JMeter's terminal `summary =` lines include the `setup_login` requests, so for the search plans they show much higher averages than the tables here. The tables count only the measured requests.

## AWS results

![Average response time vs concurrency](../../jmeter/results/avg_response_time.png)

| Request | Users | Avg (ms) | p95 (ms) | Throughput (req/s) | Errors |
|---|---:|---:|---:|---:|---:|
| login | 100 / 200 / 300 / 400 / 500 | 2,798 / 7,447 / 10,419 / 15,066 / 17,424 | 5,952 / 14,972 / 19,432 / 30,594 / 31,664 | 20.0 / 18.8 / 22.1 / 20.9 / 22.6 | 0% / 0% / 0% / 0% / **6.2%** |
| job_search | 100 … 500 | 99 / 124 / 253 / 460 / 238 | 114 / 210 / 678 / 1,624 / 575 | 48.7 / 96.3 / 93.7 / 91.7 / 92.1 | 0% at every level |
| apply (Kafka) | 100 … 500 | 104 / 117 / 428 / 742 / 957 | 122 / 194 / 1,197 / 1,793 / 2,545 | 48.5 / 77.4 / 84.1 / 72.6 / 78.9 | 0% at every level |
| event_search | 100 … 500 | 151 / 481 / 1,183 / 1,328 / 1,761 | 302 / 1,217 / 3,108 / 3,977 / 5,098 | 46.2 / 65.2 / 57.4 / 54.0 / 54.8 | 0% |
| event_register (Kafka) | 100 … 500 | 125 / 445 / 1,102 / 1,317 / 1,749 | 254 / 1,197 / 3,017 / 4,074 / 5,093 | 46.6 / 65.5 / 57.7 / 54.1 / 54.9 | 0% |

(The 500-user level was re-run after the gateway fix below; 100–400 are from the original sweep.)

| Assistant chat (AWS, 1 Ollama replica) | Users | Avg (s) | p95 (s) | Errors | Answered |
|---|---:|---:|---:|---:|---:|
| | 5 | 169.0 | 172.3 | 90% | 1 of 10 |
| | 10 | 170.3 | 170.4 | 100% | 0 of 20 |
| | 20 | 170.3 | 170.4 | 100% | 0 of 40 |
| | 50 | 170.3 | 170.4 | 100% | 0 of 100 |

Every failure at every level is the same cause: `200 not a timeout or model-unavailable reply` — Guardrail 7's 170 s turn deadline, not a server error. On AWS the assistant saturates harder than it did locally (compare the local table at the bottom: 70% errors at 5 users locally vs. 90% on AWS), most likely because this cloud node's per-core CPU speed for inference is slower than the Apple-silicon laptop the local run used, not because anything is misconfigured (see below).

### student-svc was crash-looping under load, and that was a real bug (found and fixed)

The first AWS run showed heavy, genuine errors: `p05-student-svc` was in `CrashLoopBackOff` (11–14 restarts), failing its liveness probe (`context deadline exceeded`) under the login burst. `kubectl describe nodes` showed real CPU headroom existed (~2.8 vCPU free, nodes at ~65% requested) — the pods were being throttled by their own `resources.limits.cpu: 500m` in [k8s/base/services/student.yaml](../../k8s/base/services/student.yaml), well below what the cluster could actually give them, so a bcrypt-heavy `/health` check under load missed its 3 s timeout and Kubernetes killed the pod.

Fix: raised `resources` (requests 100m→1200m, limits 500m→3000m CPU), the liveness probe timeout (3s→5s), scaled the node group 2→3 nodes, went from 2→3 replicas, and added pod anti-affinity so the replicas spread across different nodes instead of competing with each other. After the fix: 0 restarts, and job_search/apply/event all run at 0% errors at every level up to 500 users. Login's remaining error at 500 users (354 `502` responses, 14.2%) did not come from `student-svc` — its own metrics show it handling that level cleanly — which pointed at something earlier in the request path.

### The gateway (nginx) was also under-resourced, and raising it cut the 502s by more than half

The one thing every request passes through before reaching any backend service is `p05-frontend` (nginx): the gateway that proxies `/api/*`. Its own [k8s/base/frontend.yaml](../../k8s/base/frontend.yaml) had `resources.limits.cpu: 300m` — 0.3 of a core — for the pod handling *every* request to the site, with only 2 replicas. Checking actual CPU-throttling data on the running pods (`cat /sys/fs/cgroup/cpu.stat`) showed only a single, ~40ms throttle event across 13 hours — not nearly enough on its own to explain 354 failures, so this wasn't a clear-cut repeat of the student-svc bug. It was still worth testing: raised the limit to `1000m`, requests to `200m`, and replicas 2→3, redeployed (manifest-only, no image rebuild), and re-ran the 500-user level.

Result: the 502 rate dropped from 14.2% (354 of 2,500) to **6.2%** (156 of 2,500) — more than half gone, with 0% errors still on every other endpoint at every level. The remaining ~6% is a smaller version of the same `502/Bad Gateway`, consistent with a genuine AWS LoadBalancer/connection-handling limit under a sudden burst of 500 new connections, rather than anything left to fix cheaply in the application. (One side effect worth noting: between test rounds the AWS database had reverted to the small default seed — 205 students instead of 1,000 — so it had to be reseeded with `make aws-seed ARGS="--scale load --reset"` before the 500-user level could run again; the seed is deterministic, so this didn't change which data was used.)

### Assistant: scaling Ollama to 2 replicas was tried, and it didn't fix it

Since Ollama (`k8s/base/ollama.yaml`) already runs with generous resources (2–4 vCPU, 8–12 GiB, unlike student-svc's bug above), the hypothesis was that the single Ollama replica itself — not a resource limit — is the bottleneck: it processes roughly one chat completion at a time. To test this, a second Ollama pod was temporarily added (its own disk, the same model pulled fresh, joined to the existing `p05-ollama` Service so `assistant-svc` automatically load-balanced across both with no application changes) and the 5-user level was re-run.

Result: traffic did split across both pods (confirmed from each pod's own request logs: 7 requests to the original, 5 to the new one), but the error rate stayed at 90% — statistically indistinguishable from the 1-replica baseline. The reason is arithmetic, not a configuration problem: a single `qwen3:8b` chat completion takes roughly 97 s, and the deadline is 170 s, so on any one replica only the *first* queued request can finish before the deadline — a second request already needs ~194 s (97 s waiting + 97 s running). With 2 replicas each getting at least one request, the best case is **2** successes out of 10, not 10; the observed 1 success is within the noise of a 10-sample run. Doubling Ollama's replica count is therefore a real but narrow lever — it would take replicas numbering in the tens, not low single digits, to meaningfully move the error rate at just 5 concurrent users, which is not a realistic or cost-effective fix for this deployment. The infrastructure added for this test (extra node, second pod and disk) was torn down afterward; it is not part of the submitted deployment.

## Limits of the AWS test

- **Single run, not repeated trials.** Each level ran once; the cluster is paused/deleted between sessions for cost, so there was no budget to repeat levels and average out noise (see the 10-sample assistant levels above).
- **Ollama's disk is pinned to one AWS availability zone.** It is a `ReadWriteOnce` EBS volume, so its pod can only run on a node in that same zone. Scaling the node group down at the wrong moment can terminate that exact node and strand the pod until a replacement in the same zone joins — this happened once during testing and was fixed by scaling back up; it is worth knowing about before the live demo's restore.
- **The login 502s at 500 users** are attributed to the AWS LoadBalancer under a burst of new connections. Two application-level causes were checked and ruled out: `student-svc` itself (after its fix it had 0 restarts at that level, where it had been in `CrashLoopBackOff` before) and the nginx gateway's own CPU (throttling logs show negligible throttling even before its limit was raised). Giving the gateway more replicas and CPU still cut the error rate from 14.2% to 6.2%, consistent with a capacity/connection-handling limit rather than a single starved pod; this is the likely cause, not a confirmed one (no LoadBalancer-side logs were pulled).
- **The Ollama-scaling demo used only the 5-user level** for a quick, bounded check, not a full sweep, since standing up a second replica (new node, fresh 5.2 GB model pull) is itself a real cost/time cost.

## Local run (12 Nov 2026, kept for comparison)

![Average response time vs concurrency, local run](evidence/jmeter_local_20261112/avg_response_time.png)

The local run's summary and graphs are kept in [`evidence/jmeter_local_20261112/`](evidence/jmeter_local_20261112/); its raw `.jtl` files are in git history (commit `619b19b`, `jmeter/results/`), because the AWS run reused the same file names.

| Request | Users | Avg (ms) | p95 (ms) | Throughput (req/s) | Errors |
|---|---:|---:|---:|---:|---:|
| login | 100 / 200 / 300 / 400 / 500 | 2,708 / 6,394 / 9,818 / 13,473 / 17,550 | 4,501 / 8,816 / 13,361 / 18,084 / 22,237 | 23.2 / 24.8 / 25.7 / 25.9 / 25.4 | 0% at every level |
| job_search | 100 … 500 | 11 / 65 / 239 / 479 / 353 | 23 / 149 / 491 / 1,140 / 858 | 55.6 / 103.2 / 102.7 / 107.8 / 105.5 | 0% |
| apply (Kafka) | 100 … 500 | 17 / 64 / 217 / 584 / 505 | 52 / 165 / 642 / 1,392 / 1,656 | 56.9 / 99.4 / 91.8 / 88.1 / 91.3 | 0% (re-run; see note) |
| event_search | 100 … 500 | 22 / 443 / 427 / 395 / 848 | 51 / 720 / 830 / 941 / 1,827 | 59.1 / 74.5 / 73.2 / 74.5 / 72.1 | 0% |
| event_register (Kafka) | 100 … 500 | 23 / 443 / 427 / 390 / 828 | 53 / 735 / 870 / 960 / 1,550 | 59.4 / 74.3 / 73.1 / 74.5 / 71.2 | 0% |

| Assistant chat | Users | p50 (s) | p95 (s) | p99 (s) | Errors | Answered |
|---|---:|---:|---:|---:|---:|---:|
| | 5 | 147.0 | 170.7 | 170.7 | 70% | 3 of 10 |
| | 10 | 170.1 | 170.2 | 170.4 | 80% | 4 of 20 |
| | 20 | 170.1 | 170.2 | 170.3 | 90% | 4 of 40 |
| | 50 | 171.5 | 180.0 | 180.1 | 98% | 2 of 100 |

For comparison, with **one** user (`make trace-50`, 50 requests in a row) the assistant answered every request, in **39.6 s** on average.

### The apply errors were the test data's fault (found and fixed)

In the first apply run, 1.8–3.8% of requests failed, all with HTTP 400. Every failing job failed for every student who tried it and never succeeded for anyone, so the problem was the job itself, not the load.

The cause was the date. `jmeter/make_data.py` picked "open" jobs (deadline not passed) using the Mac's local date. The services check the deadline against *their* date, which is UTC. The CRUD run started at 16:08 PST, which is already 13 Nov in UTC. So jobs due on 12 Nov were handed out as open, and the API correctly refused them with "deadline has passed".

The 2-user smoke run at 15:58 PST (still 12 Nov in UTC) had no errors. About 25 of the 1,190 open jobs were affected, which is about one day's worth of deadlines. `make_data.py` now uses the UTC date. The re-run at 17:00 PST had **0 errors at every level**; the table above shows the re-run. The re-run overwrote the first run's result files, so this section is the record of the bug.

### What limited each endpoint on the laptop

The analysis below is from the local run, where JMeter, Docker Desktop and Ollama all shared the laptop's CPU — kept because it is what first found the assistant bottleneck and the apply/date bug, and because the AWS run's own bottleneck findings are in the AWS section above.

### Login: bcrypt CPU is the first bottleneck, before 100 users

- **Throughput is flat.** It stays at about **25 logins/s** from 100 to 500 users.
- **Response time grows linearly** with the number of users. That is queueing at a saturated server: by Little's law, 500 users ÷ 25.4/s ≈ 19.7 s, close to the measured average of 17.5 s, which the 10 s ramp-up lowers a little.
- **The server is out of CPU.** `p05-student-svc` sits at 540–700% mean CPU and peaks above 900% (about 9 cores, all Docker Desktop has) at every level, while MongoDB stays under 50%.
- **Each login costs about a quarter of a core-second.** A single uncontended login takes about 0.3 s (2-user run). 6.5 cores ÷ 25 logins/s ≈ 0.26 core-seconds per login, which is the bcrypt hash (cost 12).

So login is CPU-bound by design: a slow hash is what makes stolen password hashes hard to crack. The fix is more student-service replicas or CPU (the Kubernetes Deployment already runs more than one), not a cheaper hash. Login has no database bottleneck and no errors. It only gets slower.

### Job and event search: database work is cheap, and the laptop's CPU runs out first

- **Search is fast and not limited by the database.** Job search answers in about 11 ms at 100 users. Throughput levels off at about **105 req/s** from 200 users on, and stays there with zero errors. MongoDB reaches 90–99% CPU only at 400–500 users: about one core of a 9-core VM. The job and event services stay at 35–55% mean.
- **The flattening comes from the login burst.** Every JMeter user logs in first, so the first seconds of each level are a login burst, and `p05-student-svc` is again the busiest container at 450% mean. Searches running during that burst wait for CPU, which is why p95 jumps at 200–400 users.
- **This is a limit of the setup, not of the search path.** On one laptop the bcrypt work of `setup_login` competes with the search requests. On a cluster, the student service would run on its own nodes.

### Apply and event registration through Kafka: the API is the limit; the workers keep up

- **The API answers before the database write.** It answers 202 once the event is on Kafka. For apply it first stores the PDF in GridFS; for registration it checks eligibility and duplicates. So the response time measures the API, GridFS and the Kafka produce, not the database write that follows.
- **Throughput levels off** at about **90–99 req/s** (apply) and **74 req/s each** (search plus register, about 148 req/s together), with p95 at 1.7 s (apply) and 1.6–1.8 s (event) at 500 users.
- **The workers are not a bottleneck.** The consumer lag was sampled every 3 s. It never went above **13 messages** in the first run and **6** in the re-run (application worker) or **2 messages** (event worker), and both workers had caught up **1–2 s after the last request** at every level. One worker per topic writes to MongoDB faster than the APIs can accept work, so asynchronous processing adds about a second of delay, not a backlog.
- **What would show worker limits:** a slower worker (for example the memory worker, which calls Ollama), or many more producers.
- **Kafka's CPU readings are not load.** Kafka's CPU (100–350% peaks) also shows up in the login test, which sends nothing to Kafka. During apply and event it is inflated by the lag sampler itself, which starts a Java tool inside the Kafka container every 3 s.

### Assistant: model inference on one Ollama saturates at 5 users

- **Even 5 users is too many.** With 5 users, 70% of requests hit the turn deadline (Guardrail 7: 170 s) and came back as "Sorry, that took too long". At 10–50 users, 80–98% did.
- **The traces show where the time goes.** Per request, mean `model_inference` is 78–98 s for the 0.8–1.5 model calls that finished, against about 20 s per call with one user. `tool_execution` is about 0.1 s and `database` 0.02 s. In failed requests, the time recorded as `other` (50–90 s) is the model call the deadline cut off; it isn't logged as a model call.
- **Ollama works through one machine's GPU.** Concurrent requests share it, so each call gets slower in proportion to how many are in flight. Total capacity stays at about one answered turn per 40 s.
  - With 5 users, each turn needs about 40 s of model time, so 5 turns need about 200 s, more than the 170 s deadline. Concurrency only spreads the same work across everyone, and most turns miss the deadline.
  - Answered turns per minute fell from about 1.5 with one user to 0.5–0.7 at 5–20 users and 0.3 at 50. Time spent on turns that later time out is wasted, so overload lowers *useful* throughput rather than just adding latency.
- **The `queue_wait` stage stayed at about 40 ms**, even though requests clearly queued. Our stage split takes queue wait as the call's wall time minus Ollama's own `total_duration`. Ollama counts its internal waiting (or the slowdown of running several requests at once) inside `total_duration`. So the queueing is real but inside Ollama, and our trace reports it as model inference. The evidence is that model time per call rose about fivefold while the prompt and the model stayed the same.
- **At 50 users the gateway also returns 504s (31 of 100).** The assistant service handles requests on a thread pool of 40. Requests 41–50 wait for a free thread before their 170 s deadline even starts, so the whole request passes nginx's 180 s `proxy_read_timeout` and the gateway answers 504.
- **What would help:**
  - A queue or concurrency limit in front of the model that rejects work beyond about 1–2 turns at once, so admitted turns finish in time instead of all of them timing out.
  - More model capacity (more Ollama replicas or GPUs, or a smaller model).
  - Streaming replies, so the user sees progress.

### CRUD endpoints compared with the assistant

| | CRUD endpoints | Assistant |
|---|---|---|
| Work per request | Milliseconds (one bcrypt hash at most) | Tens of seconds of model time, often several model calls |
| What limits it | CPU of the service (login), or the laptop shared by everything | One model shared by every request |
| What happens under overload | Latency grows, errors stay at 0% | The deadline turns waiting into errors |
| Concurrency it handles | Hundreds of users at about 25–150 req/s | Saturated at 5 users, about 1 answered turn per 40 s |

Database work and Kafka workers were never the first bottleneck in these tests.

## Limits of the local test

- **Everything ran on one laptop.** JMeter, Docker Desktop and Ollama all compete for the same CPU. The numbers show where each path saturates first, not what the cluster on AWS would do.
- **The load is closed and has no think time.** Each user sends its next request as soon as the last answer arrives, which is harsher than real use.
- **The search levels include each user's login burst** (see above).
- **The assistant levels used 2 messages per user,** so p99 at 5 users comes from only 10 samples.
