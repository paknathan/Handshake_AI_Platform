# Performance testing with JMeter (Lab 2, Part 5)

**What was run.** Five JMeter plans (`jmeter/plans/*.jmx`) ran in non-GUI mode against the local Docker Compose stack through the nginx gateway, on 12 Nov 2026.

- **Data:** the load data set (`make seed-load`): 1,000 students, 2,000 jobs, 10,000 applications, 300 events.
- **Users:** each JMeter user is a different seeded student. It logs in once (`setup_login`, not counted), then sends its requests back to back with no think time.
- **Request counts:** 5 per user for the CRUD plans, 2 for the assistant. Ramp-up is 10 s.
- **Errors:** any status other than the expected one counts as an error. For the assistant, a timeout reply counts too.
- **Machine:** one laptop (Apple silicon, Docker Desktop) runs JMeter, the 13 containers and Ollama (qwen3:8b), and they all share its CPU.

How to run it is in `jmeter/README.md`. Every number below is in `jmeter/results/summary.md`, which `analyze.py` builds from the `.jtl` files.

**Two ways to read the results.** JMeter's terminal `summary =` lines include the `setup_login` requests, so for the search plans they show much higher averages than the tables here. The tables count only the measured requests.

## Results

![Average response time vs concurrency](../../jmeter/results/avg_response_time.png)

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

## What limits each endpoint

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

## Limits of this test

- **Everything ran on one laptop.** JMeter, Docker Desktop and Ollama all compete for the same CPU. The numbers show where each path saturates first, not what the cluster on AWS would do.
- **The load is closed and has no think time.** Each user sends its next request as soon as the last answer arrives, which is harsher than real use.
- **The search levels include each user's login burst** (see above).
- **The assistant levels used 2 messages per user,** so p99 at 5 users comes from only 10 samples.
