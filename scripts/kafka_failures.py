#!/usr/bin/env python3
"""
The three Kafka failure cases from the lab, run against the real stack (Kafka, workers, MongoDB, the API).

    make up                                       # the stack must be running (same MONGO_DB as below)
    backend/venv/bin/python scripts/kafka_failures.py
    MONGO_DB=p05_stack backend/venv/bin/python scripts/kafka_failures.py   # if you started the stack with MONGO_DB=p05_stack

    backend/venv/bin/python scripts/kafka_failures.py --k8s     # the same three cases against the Kubernetes cluster (kubectl
                                                                # must point at it; "make aws-failures"). It scales the application
                                                                # worker to one copy for the demo and back to two afterwards.

  Case 1  the same event published twice with the same key      -> the consumer is idempotent: ONE application
  Case 2  a worker is killed after it wrote, before it committed -> the event comes back; still ONE application
  Case 3  a poison message                                       -> bounded retries, then the dead-letter topic,
                                                                    and the messages behind it are still processed

It prints what it does and what it sees, and saves the transcript to docs/lab2/evidence/kafka_failures.txt
(kafka_failures_k8s.txt for --k8s). Needs: docker (or kubectl), the stack running, and pymongo (the backend virtualenv has it).
The test records it creates are named "Failure demo".
"""
import argparse
import base64
import http.cookiejar
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
TOPIC = "p05.application.created"
GROUP = "p05-application-worker"
PASSWORD = "Password123!"
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
KAFKA_BIN = "/opt/kafka/bin"
results: dict[str, bool] = {}


# ---------------------------------------------------------------- output
class Tee:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file, self.stdout = open(path, "w", encoding="utf-8"), sys.stdout

    def write(self, text):
        self.stdout.write(text)
        self.file.write(text)

    def flush(self):
        self.stdout.flush()
        self.file.flush()


def say(text: str = "") -> None:
    print(text)


def heading(text: str) -> None:
    print(f"\n{'=' * 78}\n{text}\n{'=' * 78}")


def verdict(case: str, passed: bool, why: str) -> None:
    results[case] = passed
    print(f"\n>>> {case}: {'PASSED' if passed else 'FAILED'}  {why}")


# ---------------------------------------------------------------- where the stack runs: Docker Compose or Kubernetes
def sh(*cmd: str, stdin: str | None = None, env: dict | None = None) -> str:
    out = subprocess.run(cmd, input=stdin, capture_output=True, text=True, env={**os.environ, **(env or {})}, cwd=ROOT)
    return (out.stdout + out.stderr).strip()


class Docker:
    """The stack started with `make up`."""
    mode = "Docker Compose"
    evidence = ROOT / "docs" / "lab2" / "evidence" / "kafka_failures.txt"
    api = "http://localhost:9050/api"

    def kafka(self, tool: str, *args: str, stdin: str | None = None) -> str:
        return sh("docker", "exec", "-i", "p05-kafka", f"{KAFKA_BIN}/{tool}", "--bootstrap-server", "localhost:9092", *args, stdin=stdin)

    def worker_log(self, lines: int) -> list[str]:
        return sh("docker", "logs", "--tail", str(lines), "p05-application-worker").splitlines()

    def stack(self) -> str:
        return ", ".join(sorted(sh("docker", "ps", "--format", "{{.Names}}").split()))

    def start_paused_worker(self, seconds: int) -> None:
        say(f"\n  $ WORKER_DEMO_PAUSE_SECONDS={seconds} docker compose up -d --force-recreate p05-application-worker")
        sh("docker", "compose", "up", "-d", "--force-recreate", "p05-application-worker", env={"WORKER_DEMO_PAUSE_SECONDS": str(seconds)})

    def kill_worker(self) -> None:
        say("\n  $ docker kill p05-application-worker        <- killed between the write and the commit")
        sh("docker", "kill", "p05-application-worker")

    def restart_worker(self) -> None:
        say("\n  $ WORKER_DEMO_PAUSE_SECONDS=0 docker compose up -d --force-recreate p05-application-worker     (restart, no pause)")
        sh("docker", "compose", "up", "-d", "--force-recreate", "p05-application-worker", env={"WORKER_DEMO_PAUSE_SECONDS": "0"})

    def mongo(self) -> tuple[str, str, str]:
        return os.environ.get("MONGO_USER", "handshake"), os.environ.get("MONGO_PASSWORD", "changeme"), "localhost:9052"

    def finish(self) -> None:
        pass


class K8s:
    """The cluster kubectl points at (EKS, or a local cluster)."""
    mode = "Kubernetes"
    evidence = ROOT / "docs" / "lab2" / "evidence" / "kafka_failures_k8s.txt"
    ns = "p05-handshake"
    worker = "deploy/p05-application-worker"

    def __init__(self) -> None:
        self.forward: subprocess.Popen | None = None
        host = sh("kubectl", "get", "svc", "p05-frontend", "-n", self.ns, "-o", "jsonpath={.status.loadBalancer.ingress[0].hostname}{.status.loadBalancer.ingress[0].ip}")
        self.api = f"http://{host}/api" if host and " " not in host and "error" not in host.lower() else "http://localhost:9050/api"

    def kafka(self, tool: str, *args: str, stdin: str | None = None) -> str:
        return sh("kubectl", "exec", "-i", "-n", self.ns, "p05-kafka-0", "--", f"{KAFKA_BIN}/{tool}", "--bootstrap-server", "localhost:9092", *args, stdin=stdin)

    def worker_log(self, lines: int) -> list[str]:
        return sh("kubectl", "logs", "-n", self.ns, "-l", "app=p05-application-worker", "--tail", str(lines),
                  "--max-log-requests", "10", "--prefix=false").splitlines()

    def stack(self) -> str:
        return ", ".join(sorted(p.split("/")[-1] for p in sh("kubectl", "get", "pods", "-n", self.ns, "-o", "name").split()))

    def _set_pause(self, seconds: int) -> None:
        sh("kubectl", "set", "env", self.worker, "-n", self.ns, f"WORKER_DEMO_PAUSE_SECONDS={seconds}")

    def start_paused_worker(self, seconds: int) -> None:
        say(f"\n  $ kubectl scale {self.worker} --replicas=1 && kubectl set env {self.worker} WORKER_DEMO_PAUSE_SECONDS={seconds}")
        sh("kubectl", "scale", self.worker, "-n", self.ns, "--replicas=1")   # one copy, so we know which one holds the message
        self._set_pause(seconds)
        sh("kubectl", "rollout", "status", self.worker, "-n", self.ns, "--timeout=180s")
        # A rolling update leaves the OLD pod running for a few seconds, and the new pod counts as ready the moment its container
        # starts (it then waits for MongoDB and the topics). Wait until the old pod is gone and the new one is consuming, so that
        # only the paused copy can pick up the message we are about to send.
        wait_until(self._only_the_new_worker_is_consuming, 180, "the paused worker to be the only one running and consuming", every=2)

    def _only_the_new_worker_is_consuming(self) -> bool:
        pods = sh("kubectl", "get", "pods", "-n", self.ns, "-l", "app=p05-application-worker", "-o", "name").split()
        return len(pods) == 1 and "started: consuming" in sh("kubectl", "logs", "-n", self.ns, pods[0])

    def kill_worker(self) -> None:
        say("\n  $ kubectl delete pod -l app=p05-application-worker --force --grace-period=0     <- killed between the write and the commit")
        sh("kubectl", "delete", "pod", "-n", self.ns, "-l", "app=p05-application-worker", "--force", "--grace-period=0")

    def restart_worker(self) -> None:
        say("\n  $ kubectl set env deploy/p05-application-worker WORKER_DEMO_PAUSE_SECONDS=0     (Kubernetes has already started a replacement pod)")
        self._set_pause(0)

    def mongo(self) -> tuple[str, str, str]:
        """Reach MongoDB in the cluster through a temporary port-forward; the password is read from the cluster's Secret, never printed."""
        user = sh("kubectl", "get", "configmap", "p05-config", "-n", self.ns, "-o", "jsonpath={.data.MONGO_USER}") or "handshake"
        encoded = sh("kubectl", "get", "secret", "p05-secrets", "-n", self.ns, "-o", "jsonpath={.data.MONGO_PASSWORD}")
        password = base64.b64decode(encoded).decode() if encoded else os.environ.get("MONGO_PASSWORD", "")
        self.forward = subprocess.Popen(["kubectl", "port-forward", "-n", self.ns, "svc/p05-mongo", "27018:27017"],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            with socket.socket() as probe:
                if probe.connect_ex(("localhost", 27018)) == 0:
                    break
            time.sleep(0.5)
        return user, password, "localhost:27018"

    def finish(self) -> None:
        sh("kubectl", "set", "env", self.worker, "-n", self.ns, "WORKER_DEMO_PAUSE_SECONDS=0")
        sh("kubectl", "scale", self.worker, "-n", self.ns, "--replicas=2")
        sh("kubectl", "rollout", "status", self.worker, "-n", self.ns, "--timeout=180s")
        if self.forward:
            self.forward.terminate()


ENV: Docker | K8s = Docker()


def kafka(tool: str, *args: str, stdin: str | None = None) -> str:
    return ENV.kafka(tool, *args, stdin=stdin)


def produce(topic: str, key: str, value: str) -> None:
    """Publish one message exactly as written (a producer that does not know about our envelope)."""
    kafka("kafka-console-producer.sh", "--topic", topic, "--property", "parse.key=true", "--property", "key.separator=|",
          stdin=f"{key}|{value}\n")


def group_lag() -> int:
    """Messages the application-worker group has not committed yet (0 = everything handled and committed).
    For each partition: log-end offset minus the committed offset (a partition never committed counts from 0)."""
    out = kafka("kafka-consumer-groups.sh", "--describe", "--group", GROUP)
    lag = 0
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0] == GROUP and parts[1] == TOPIC and parts[4].isdigit():
            lag += int(parts[4]) - (int(parts[3]) if parts[3].isdigit() else 0)
    return lag


def worker_log(lines: int = 40) -> list[str]:
    return ENV.worker_log(lines)


def show_log(match: tuple[str, ...], limit: int = 8, since_marker: str | None = None) -> None:
    lines = [ln for ln in worker_log(120) if any(m in ln for m in match)]
    for ln in lines[-limit:]:
        say(f"    worker log | {ln.split(' ', 2)[-1] if ln[:2] == '20' else ln}")


def wait_until(check, timeout: float, what: str, every: float = 0.5):
    end = time.time() + timeout
    while time.time() < end:
        value = check()
        if value:
            return value
        time.sleep(every)
    raise TimeoutError(f"gave up waiting for: {what}")


def event_json(event_id: str, payload: dict) -> str:
    return json.dumps({"event_id": event_id, "type": TOPIC, "occurred_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                       "trace_id": str(uuid.uuid4()), "payload": payload}, separators=(",", ":"))


def application_payload(app_id: int, student_id: int, job_id: int) -> dict:
    return {"application_id": app_id, "student_id": student_id, "job_id": job_id,
            "resume_path": f"uploads/resumes/demo_{app_id}.pdf",
            "applied_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")}


# ---------------------------------------------------------------- API helper (a tiny browser)
class Api:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, method: str, path: str, body=None, files=None):
        data, headers = None, {}
        if files:
            boundary = uuid.uuid4().hex
            name, (filename, content, ctype) = next(iter(files.items()))
            data = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"; filename=\"{filename}\"\r\nContent-Type: {ctype}\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        try:
            with self.opener.open(urllib.request.Request(self.base + path, data=data, headers=headers, method=method), timeout=30) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--k8s", action="store_true", help="run against the Kubernetes cluster kubectl points at (default: Docker Compose)")
    parser.add_argument("--api", default=None, help="the API base URL (default: the gateway of the chosen stack)")
    args = parser.parse_args()
    global ENV
    ENV = K8s() if args.k8s else Docker()
    args.api = args.api or ENV.api
    sys.stdout = Tee(ENV.evidence)

    db_name = os.environ.get("MONGO_DB", "p05_handshake")
    user, password, host = ENV.mongo()
    mongo = MongoClient(f"mongodb://{quote_plus(user)}:{quote_plus(password)}@{host}/?authSource=admin", serverSelectionTimeoutMS=8000)
    db = mongo[db_name]
    tag = uuid.uuid4().hex[:6]

    heading(f"Kafka failure cases  |  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  |  {ENV.mode}  |  database {db_name}  |  topic {TOPIC}")
    say("Stack: " + ENV.stack())

    # ---- a company with a job, and a student, made through the real API
    co, st = Api(args.api), Api(args.api)
    co.call("POST", "/auth/company/signup", {"name": f"Failure demo Co {tag}", "email": f"fd.co.{tag}@example.com", "password": PASSWORD})
    status, job = co.call("POST", "/companies/me/jobs", {"title": f"Failure demo job {tag}", "category": "internship", "location": "San Jose"})
    status, student = st.call("POST", "/auth/student/signup", {"name": f"Failure demo student {tag}", "email": f"fd.st.{tag}@example.com", "password": PASSWORD})
    if status != 201:
        say(f"Could not create the demo student: {status} {student}. Is the stack running (make up)?")
        return 2
    say(f"Created a company, a job (id {job['id']}) and a student (id {student['id']}) through the API.")

    # =========================================================================================== case 1
    heading("FAILURE CASE 1: the same event published twice with the same key (an idempotent consumer)")
    say("A producer retry (or a network hiccup) can deliver one event twice. We publish the SAME event, with the same")
    say("event_id and the same key, two times. The application worker must store ONE application, not two.")
    app_id = 910_000_000 + int(tag, 16) % 1_000_000
    event_id = f"demo-duplicate-{tag}"
    message = event_json(event_id, application_payload(app_id, student["id"], job["id"]))
    say(f"\n  event_id = {event_id}   application_id = {app_id}   key = {app_id}")
    for n in (1, 2):
        produce(TOPIC, str(app_id), message)
        say(f"  published copy {n}")
    wait_until(lambda: group_lag() == 0 and db.applications.count_documents({"_id": app_id}) >= 1, 40, "worker to handle both copies")
    time.sleep(1.5)
    stored = db.applications.count_documents({"_id": app_id})
    processed = db.processed_events.count_documents({"event_id": event_id})
    say(f"\n  applications with id {app_id} in MongoDB : {stored}")
    say(f"  processed_events recorded for the event  : {processed}")
    say(f"  consumer group lag                       : {group_lag()}  (0 = both copies were read and committed)")
    show_log((event_id, str(app_id)))
    verdict("Case 1 (duplicate event)", stored == 1 and processed == 1,
            f"two copies were delivered, the database holds {stored} application and {processed} processed-event record")

    # =========================================================================================== case 2
    heading("FAILURE CASE 2: the worker is killed after it wrote but before it committed the offset")
    say("The offset is the worker's bookmark in Kafka. We commit it only AFTER the database write. To show what that buys,")
    say("we start the worker with a 25 s pause between the write and the commit (WORKER_DEMO_PAUSE_SECONDS), send a real")
    say("application through the API, and kill the worker inside that window.")
    ENV.start_paused_worker(25)
    wait_until(lambda: any("started: consuming" in ln for ln in worker_log(30)), 60, "the demo worker to start")
    other = Api(args.api)
    other.call("POST", "/auth/student/signup", {"name": f"Failure demo kill {tag}", "email": f"fd.kill.{tag}@example.com", "password": PASSWORD})
    status, accepted = other.call("POST", f"/jobs/{job['id']}/apply", files={"resume": ("resume.pdf", PDF, "application/pdf")})
    say(f"\n  POST /api/jobs/{job['id']}/apply -> HTTP {status}, application id {accepted.get('id')}  (accepted and queued on Kafka)")
    kill_id = accepted["id"]
    wait_until(lambda: db.applications.count_documents({"_id": kill_id}) == 1, 30, "the worker to write the application")
    wait_until(lambda: any("DEMO: event" in ln for ln in worker_log(30)), 30, "the worker to reach the pause")
    kill_event = next(ln for ln in worker_log(30) if "DEMO: event" in ln).split("DEMO: event ")[1].split()[0]
    lag_paused = group_lag()
    say(f"  the worker wrote application {kill_id} to MongoDB, and is now pausing before it commits (event {kill_event})")
    say(f"  unread messages for the group right now: {lag_paused}  (>= 1: Kafka has not been told this message is done)")
    show_log(("DEMO", "stored"), limit=3)
    ENV.kill_worker()
    lag_after_kill = group_lag()
    say(f"  unread messages after the kill: {lag_after_kill}   application {kill_id} in MongoDB: {db.applications.count_documents({'_id': kill_id})}"
        "  (the write survived the kill; the bookmark did not move)")
    ENV.restart_worker()
    say("  (Kafka notices the dead worker after its 10 s session timeout, then hands the partition to the new one.)")
    started = time.time()
    wait_until(lambda: any(kill_event in ln and "offset committed" in ln for ln in worker_log(60)), 120, "the redelivered event to be handled")
    redelivered_after = time.time() - started
    time.sleep(1)
    stored = db.applications.count_documents({"_id": kill_id})
    lag_end = group_lag()
    say(f"\n  the event came BACK after {redelivered_after:.0f} s and was handled again; unread messages now: {lag_end}; application {kill_id} in MongoDB: {stored}")
    show_log((kill_event, "started"), limit=5)
    verdict("Case 2 (worker killed before commit)", lag_paused >= 1 and lag_after_kill >= 1 and lag_end == 0 and stored == 1,
            f"the event was NOT lost (redelivered after the restart) and NOT duplicated ({stored} application). "
            "Redelivery is normal: Kafka is 'at least once', and the idempotent handler makes the repeat harmless.")

    # =========================================================================================== case 3
    heading("FAILURE CASE 3: a poison message (bounded retries, then the dead-letter topic)")
    say("A poison message is one no amount of retrying can fix. It must not block the messages behind it. We publish, with")
    say("one key so they share a partition and stay in order: (a) an event with no application_id, (b) bytes that are not")
    say("JSON at all, then (c) a perfectly good application. The worker retries (a) 3 times, dead-letters (a) and (b), and")
    say("must still store (c).")
    status, job3 = co.call("POST", "/companies/me/jobs", {"title": f"Failure demo job B {tag}", "category": "internship", "location": "San Jose"})
    say(f"\n  (a different job, id {job3['id']}, so the good application below is not a repeat of case 1's student+job pair)")
    key = str(920_000_000 + int(tag, 16) % 1_000_000)
    poison_event = f"demo-poison-{tag}"
    good_id = int(key) + 1
    produce(TOPIC, key, event_json(poison_event, {"note": "poison: this payload has no application_id"}))
    say(f"\n  (a) published a valid-looking event that always fails            event_id {poison_event}")
    produce(TOPIC, key, f"this is not json {tag}")
    say(f"  (b) published bytes that are not an event                         'this is not json {tag}'")
    produce(TOPIC, key, event_json(f"demo-good-{tag}", application_payload(good_id, student["id"], job3["id"])))
    say(f"  (c) published a good application behind them                      application_id {good_id}")
    wait_until(lambda: db.applications.count_documents({"_id": good_id}) == 1 and group_lag() == 0, 60, "the worker to get past the poison")
    say(f"\n  the good application {good_id} behind the poison messages was stored: {db.applications.count_documents({'_id': good_id}) == 1}")
    say("  worker log (retries, then dead-lettering):")
    show_log((poison_event, "attempt", "moved to p05.dlq", "not a valid event"), limit=8)
    say("\n  $ kafka-console-consumer --topic p05.dlq --from-beginning --property print.headers=true")
    dlq = kafka("kafka-console-consumer.sh", "--topic", "p05.dlq", "--from-beginning", "--timeout-ms", "10000",
                "--property", "print.headers=true", "--property", "print.key=true")
    mine = [ln for ln in dlq.splitlines() if poison_event in ln or f"this is not json {tag}" in ln]
    for ln in mine:
        headers, _, rest = ln.partition("\t")
        say(f"    DLQ | {headers}")
        say(f"          message: {rest.split(chr(9))[-1][:110]}")
    retried = any("x-attempts:3" in ln.replace(" ", "") for ln in mine if poison_event in ln)
    immediate = any("x-attempts:0" in ln.replace(" ", "") for ln in mine if "not json" in ln)
    verdict("Case 3 (poison message)", len(mine) == 2 and retried and immediate and db.applications.count_documents({"_id": good_id}) == 1,
            "the failing event was retried 3 times and parked on p05.dlq, the non-JSON bytes were parked at once (retrying "
            "cannot help), and the good application behind them was still stored: the pipeline kept going.")

    heading("SUMMARY")
    for case, passed in results.items():
        say(f"  {'PASSED' if passed else 'FAILED'}  {case}")
    ENV.finish()
    say(f"\nTranscript saved to {ENV.evidence.relative_to(ROOT)}")
    return 0 if all(results.values()) and len(results) == 3 else 1


if __name__ == "__main__":
    sys.exit(main())
