#!/usr/bin/env python3
"""
Draws the two architecture diagrams as SVG (docs/lab2/diagrams/*.svg). Standard library only.

    python3 docs/lab2/diagrams/make_diagrams.py            # rewrites the .svg files
    python3 docs/lab2/diagrams/make_diagrams.py --png      # also makes the .png files for the report (uses Google Chrome, headless)

Kept as a script so the diagrams can be changed in text and redrawn, instead of being pictures nobody can edit.
"""
import pathlib
import subprocess
import sys
from xml.sax.saxutils import escape

HERE = pathlib.Path(__file__).parent
FONT = "font-family='Helvetica, Arial, sans-serif'"
COLORS = {  # fill, stroke
    "web": ("#e8f1fb", "#3b78b8"), "svc": ("#eef6ec", "#4d8f3f"), "kafka": ("#fdf0e1", "#d4812a"),
    "data": ("#f3ecfa", "#7a4fb0"), "worker": ("#fff8dc", "#b59b1c"), "ai": ("#fbeaf0", "#b8416b"),
    "cloud": ("#eef0f3", "#5b6573"), "dlq": ("#fdeaea", "#c0392b"), "plain": ("#ffffff", "#7c8696"),
}


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h, self.parts = w, h, []
        self.parts.append(f"<rect width='{w}' height='{h}' fill='white'/>")
        self.text(w / 2, 34, title, size=22, weight="bold", anchor="middle")

    def text(self, x, y, s, size=13, weight="normal", anchor="start", fill="#1f2933", italic=False):
        style = " font-style='italic'" if italic else ""
        self.parts.append(f"<text x='{x}' y='{y}' {FONT} font-size='{size}' font-weight='{weight}' text-anchor='{anchor}' fill='{fill}'{style}>{escape(s)}</text>")

    def group(self, x, y, w, h, label, kind="cloud"):
        fill, stroke = COLORS[kind]
        self.parts.append(f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='14' fill='{fill}' fill-opacity='0.45' stroke='{stroke}' stroke-width='1.6' stroke-dasharray='7 5'/>")
        self.text(x + 14, y + 22, label, size=13, weight="bold", fill=stroke)

    def box(self, x, y, w, h, title, lines=(), kind="plain", size=14):
        fill, stroke = COLORS[kind]
        self.parts.append(f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='9' fill='{fill}' stroke='{stroke}' stroke-width='1.8'/>")
        top = y + (22 if lines else h / 2 + 5)
        self.text(x + w / 2, top, title, size=size, weight="bold", anchor="middle")
        for i, line in enumerate(lines):
            self.text(x + w / 2, top + 18 + i * 16, line, size=11.5, anchor="middle", fill="#4a5563")

    def arrow(self, x1, y1, x2, y2, label="", dashed=False, color="#4a5563", lx=None, ly=None, anchor="middle"):
        dash = " stroke-dasharray='6 4'" if dashed else ""
        self.parts.append(f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{color}' stroke-width='1.8'{dash} marker-end='url(#arrow)'/>")
        if label:
            self.text(lx if lx is not None else (x1 + x2) / 2, ly if ly is not None else (y1 + y2) / 2 - 6, label, size=11, anchor=anchor, fill=color, italic=True)

    def save(self, name):
        defs = "<defs><marker id='arrow' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='8' markerHeight='8' orient='auto-start-reverse'><path d='M0 0 L10 5 L0 10 z' fill='#4a5563'/></marker></defs>"
        body = "".join(self.parts)
        (HERE / name).write_text(f"<svg xmlns='http://www.w3.org/2000/svg' width='{self.w}' height='{self.h}' viewBox='0 0 {self.w} {self.h}'>{defs}{body}</svg>\n")


# ====================================================================================== Kafka
k = Svg(1200, 600, "Kafka: asynchronous flows (p05, Part 2)")
k.group(20, 60, 270, 420, "APIs publish, then reply 202", "svc")
k.box(40, 96, 230, 84, "application-svc", ["POST /jobs/{id}/apply", "PUT .../resume  ·  status change"], "svc")
k.box(40, 202, 230, 64, "event-svc", ["POST /events/{id}/register"], "svc")
k.box(40, 292, 230, 92, "assistant-svc", ["registers a student for an event", "by calling event-svc over HTTP"], "ai")
k.arrow(155, 292, 155, 266, "HTTP", dashed=True, color="#b8416b", lx=175, ly=284, anchor="start")
k.box(40, 410, 230, 56, "job-svc", ["a company posts a job"], "svc")

k.group(330, 60, 410, 420, "Kafka broker p05-kafka  (KRaft, acks=all)", "kafka")
topics = ["p05.application.created", "p05.application.updated", "p05.application.status_changed", "p05.event.registration_created", "p05.job.created"]
for i, t in enumerate(topics):
    k.box(350, 92 + i * 62, 370, 50, t, ["3 partitions: p0 | p1 | p2   (key = entity id)"], "kafka", size=13)
k.box(350, 410, 370, 56, "p05.dlq   (dead-letter topic)", ["messages that failed for good, reason in the headers"], "dlq", size=13)

k.arrow(270, 118, 350, 117)    # application-svc -> created
k.arrow(270, 138, 350, 179)    # -> updated
k.arrow(270, 158, 350, 241)    # -> status_changed
k.arrow(270, 234, 350, 303)    # event-svc -> registration_created
k.arrow(270, 438, 350, 365)    # job-svc -> job.created

k.group(790, 60, 390, 420, "Workers (one image, 4 deployments)", "worker")
workers = [("application-worker  (2 copies)", "stores the application · swaps the resume"), ("notification-worker", "notifies the student"),
           ("event-worker", "stores the registration"), ("job-index-worker", "adds the job to the search index")]
for i, (w, d) in enumerate(workers):
    k.box(810, 92 + i * 70, 350, 58, w, [d], "worker", size=13)
k.arrow(720, 117, 810, 121)    # created -> application-worker
k.arrow(720, 179, 810, 134)    # updated -> application-worker
k.arrow(720, 241, 810, 191)    # status_changed -> notification-worker
k.arrow(720, 303, 810, 261)    # registration_created -> event-worker
k.arrow(720, 365, 810, 331)    # job.created -> job-index-worker
k.box(810, 390, 350, 76, "MongoDB", ["idempotent write, THEN commit the offset", "applications · registrations · notifications · job_index"], "data", size=14)
k.arrow(985, 372, 985, 390, "")
k.arrow(810, 340, 720, 420, "3 failed tries / not valid JSON", dashed=True, color="#c0392b", lx=760, ly=396)

k.text(30, 512, "1. The API waits for Kafka to acknowledge, then answers 202 (503 if Kafka is down).    2. A worker commits its offset only AFTER the database write.", size=12.5)
k.text(30, 534, "3. Handlers are idempotent (id from the event, unique indexes, processed_events): a redelivered message changes nothing.    4. 3 tries, then p05.dlq.", size=12.5)
k.text(30, 562, "Shown with real kills: duplicate event -> 1 row  ·  worker killed after the write -> redelivered, still 1 row  ·  poison message -> dead-lettered, pipeline continues", size=12.5, fill="#7a4fb0")
k.save("kafka-architecture.svg")

# ====================================================================================== system on AWS
s = Svg(1240, 720, "Handshake on AWS: EKS, ECR, Kafka, MongoDB (p05, Part 1)")
s.box(30, 70, 190, 56, "Browser", ["student or company"], "web")
s.box(30, 168, 190, 70, "AWS load balancer", ["internet-facing (NLB)", "the only public address"], "cloud")
s.arrow(125, 126, 125, 168, "HTTP")
s.group(250, 60, 970, 610, "AWS EKS cluster p05-handshake  ·  namespace p05-handshake  ·  2 x m5.xlarge", "cloud")
s.box(270, 100, 930, 62, "p05-frontend: nginx = the website + API gateway   (2 copies)", ["routes /api/<path> to the service that owns the path, by Kubernetes service name"], "web", size=14)
s.arrow(220, 203, 262, 203, "")
s.arrow(262, 203, 262, 131, "")
s.arrow(262, 131, 270, 131, "")

names = [("student", 9054), ("company", 9055), ("job", 9056), ("application", 9057), ("event", 9058), ("assistant", 9059)]
for i, (n, port) in enumerate(names):
    x = 270 + i * 156
    lines = [f"port {port}", "2 copies"] + (["calls other svcs over HTTP"] if n == "assistant" else [])
    s.box(x, 200, 146, 86, f"p05-{n}-svc", lines, "ai" if n == "assistant" else "svc", size=13)
    s.arrow(x + 73, 162, x + 73, 200, "")

s.box(270, 350, 270, 96, "p05-mongo  (StatefulSet)", ["all collections + GridFS (resumes, pictures)", "sessions · conversations"], "data")
s.arrow(405, 286, 405, 350, "every service reads / writes", lx=412, ly=326, anchor="start")
s.box(580, 350, 300, 96, "p05-kafka  (StatefulSet)", ["6 topics x 3 partitions", "reachable only inside the cluster: p05-kafka:9092"], "kafka")
s.arrow(655, 286, 655, 350, "")
s.arrow(740, 286, 740, 350, "publish events", lx=748, ly=326, anchor="start")
s.arrow(1016, 286, 840, 350, "")
s.box(960, 350, 240, 96, "p05-ollama", ["the language model server", "model stored on an EBS disk"], "ai")
s.arrow(1100, 286, 1100, 350, "model calls", lx=1108, ly=326, anchor="start")

s.box(580, 510, 300, 92, "Workers  (Deployments)", ["application x2 · notification", "event · job-index"], "worker")
s.arrow(730, 446, 730, 510, "consume", lx=738, ly=486, anchor="start")
s.arrow(580, 556, 470, 446, "idempotent writes", lx=470, ly=520, anchor="end")
s.box(270, 510, 270, 70, "EBS disks (gp3)", ["mongo · kafka · ollama volumes"], "cloud")
s.arrow(405, 446, 405, 510, "persist", lx=412, ly=484, anchor="start")
s.box(930, 510, 270, 70, "Secret p05-secrets", ["MongoDB password, made with kubectl"], "plain")

s.group(30, 300, 200, 360, "Deployment path", "cloud")
s.box(45, 335, 170, 70, "GitHub Actions", ["deploy.yml, OIDC login", "(no stored AWS keys)"], "plain")
s.box(45, 445, 170, 70, "Amazon ECR", ["8 images, p05-student", "... p05-worker, p05-frontend"], "cloud")
s.box(45, 555, 170, 70, "infra/ and k8s/", ["eksctl, deploy.sh,", "kustomize overlays"], "plain")
s.arrow(130, 405, 130, 445, "push")
s.arrow(215, 480, 262, 480, "")
s.text(268, 484, "pulled by the nodes", size=11, fill="#4a5563", italic=True)
s.text(250, 700, "Users reach only the load balancer. Kafka and MongoDB have no public address. Data survives pod restarts on EBS; the node group can be paused to stop paying.", size=12, fill="#4a5563")
s.save("system-architecture-aws.svg")
print("wrote", *sorted(p.name for p in HERE.glob("*.svg")))

if "--png" in sys.argv:
    chrome = pathlib.Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    for name, (w, h) in {"kafka-architecture": (1200, 600), "system-architecture-aws": (1240, 720)}.items():
        subprocess.run([str(chrome), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                        f"--window-size={w},{h}", f"--screenshot={HERE / (name + '.png')}", f"file://{HERE / (name + '.svg')}"],
                       check=True, capture_output=True)
    print("wrote PNGs (2x):", *sorted(p.name for p in HERE.glob("*.png")))
