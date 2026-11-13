# JMeter performance tests (Lab 2, Part 5)

Five test plans, one per endpoint the lab names. All run against the nginx gateway (`localhost:9050`) in non-GUI mode.

| Plan | Measured request(s) | Levels (users) | Expected status |
|---|---|---|---|
| `plans/login.jmx` | `login`: `POST /api/auth/student/login` (bcrypt check, new session) | 100 200 300 400 500 | 200 |
| `plans/job_search.jmx` | `job_search`: `GET /api/jobs?q=…&city=…` | 100 200 300 400 500 | 200 |
| `plans/apply.jmx` | `apply`: `POST /api/jobs/{id}/apply`, multipart with a PDF resume. The API stores the file, puts `application.created` on Kafka and answers; the application worker writes the application | 100 200 300 400 500 | 202 |
| `plans/event.jmx` | `event_search`: `GET /api/events?city=…` and `event_register`: `POST /api/events/{id}/register` (Kafka → event worker) | 100 200 300 400 500 | 200 / 202 |
| `plans/assistant.jmx` | `assistant_chat`: `POST /api/assistant/chat` with a question that needs a tool call | 5 10 20 50 | 200, and not a timeout or "model unavailable" reply |

Every plan has the same structure (see `build_plans.py`, which writes them):

- One thread is one student, with its own cookie jar and so its own session.
- Each thread reads one CSV row and logs in once. That login is labelled `setup_login` and is not part of the results.
- The thread then sends `loops` requests back to back, with no think time. That is 5 requests for the CRUD plans and 2 for the assistant.

With ramp-up 10 s, all users are active within 10 s.

Any HTTP status other than the expected one counts as an error, and so does a connection failure or a timeout. The timeout is 60 s for CRUD and 200 s for the assistant.

## Test data

Run `make seed-load` first. It loads the large data set: 1,000 students, 100 companies, 2,000 jobs, 10,000 applications, 300 events and 2,000 registrations, all with SEED=5 and the password `Password123!`. It replaces the current data.

Before every level, `make_data.py` reads MongoDB and writes `data/<plan>.csv` with one row per thread. Each row only contains requests that can succeed, so an error in the results is the system's and not the test data's:

- **apply:** open jobs the student hasn't applied to.
- **event:** events the student is eligible for and not registered for.
- **assistant:** students with no stored conversation.

Rows already handed out are remembered in `data/used_*.txt`, so the next level never repeats them. `make seed-load` clears these files.

## Run

```bash
brew install jmeter                     # needs Java; check: jmeter --version
backend/venv/bin/pip install -r jmeter/requirements.txt    # matplotlib, for the graphs
make up && make seed-load               # the stack, then the load data set
LEVELS=2 jmeter/run.sh crud             # smoke: 2 users per plan, should show 0% errors
make load-crud                          # login, job_search, apply, event at 100..500 users
make load-assistant                     # assistant at 5, 10, 20, 50 users (Ollama running on the Mac)
make load-report                        # rebuild summary.md and the graphs from the results
```

Settings are environment variables: `LEVELS`, `LOOPS`, `RAMPUP`, `HOST`, `PORT`, `PROTOCOL`, `COOLDOWN`, `JMETER`. To test the AWS endpoint, set `HOST=<the load balancer's name> PORT=80`.

To look at a plan in the GUI, run `jmeter -t jmeter/plans/apply.jmx -Jdata_dir=$PWD/jmeter/data`.

## Results (`results/`)

| File | What it is |
|---|---|
| `<plan>_<users>.jtl` | Every sample (raw results, CSV) |
| `summary.md`, `summary.csv` | Per request and level: samples, average, p50, p95, p99, max, throughput, error rate. Also the evidence per level: busiest containers by CPU, Kafka consumer lag and how long the workers took to catch up, and the assistant's stage times read from the `traces` collection |
| `avg_response_time.png` | Average response time against concurrency, the graph the lab asks for |
| `crud_throughput_errors.png`, `assistant_latency.png` | Throughput and error rate for the CRUD plans; p50/p95/p99 and error rate for the assistant |
| `<plan>_<users>_stats.csv` | `docker stats` every 2 s during the level |
| `<plan>_<users>_lag.txt` | Consumer-group lag snapshots every 3 s (apply and event) |
| `html/<plan>_<users>/index.html` | JMeter's HTML dashboard. Not committed; use it for screenshots |

## Reading the results for the analysis

These are the questions to answer from `summary.md`, and where the evidence is:

- **Login:** bcrypt is deliberately slow and CPU-bound. Does `p05-student-svc` sit at its CPU limit while response time grows roughly linearly with users? Rising times at flat throughput mean requests are queueing for the CPU.
- **Job and event search:** this is database work. Compare MongoDB's CPU with the service's.
- **Apply and register:** the API only queues the event, so its response time measures the API, GridFS and the Kafka produce. The database write happens later, in the worker. **Worker capacity** shows up as consumer lag and in how long the workers take to catch up after the last request, not in the response time.
- **Assistant:** one Ollama on the Mac serves the model calls, by default one request at a time (`OLLAMA_NUM_PARALLEL`). The trace stages split each request's time into `queue_wait` (waiting for the model) and `model_inference` (the model's own time). As users increase, `queue_wait` should grow while `model_inference` stays about the same. Requests that pass the 170 s turn deadline come back as timeout replies and count as errors.
- **CRUD compared with the assistant:** CRUD requests take milliseconds and scale to hundreds of users. An assistant request takes tens of seconds and saturates at a handful of users, because every turn needs the one model several times.

JMeter, Docker Desktop and Ollama all run on the same laptop and compete for its CPU. Say so in the report.
