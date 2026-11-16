#!/usr/bin/env python3
"""
Lab 2, Part 5: summarize the JMeter results in jmeter/results/ and draw the graphs.

    backend/venv/bin/python jmeter/analyze.py          (run.sh calls it at the end)
    backend/venv/bin/python jmeter/analyze.py --remote (the run targeted a remote host, e.g. the AWS load balancer)

With --remote the CPU, Kafka-lag and trace evidence is left out: run.sh samples those from the LOCAL Docker stack and
MongoDB, which say nothing about a remote deployment.

For every plan and concurrency level (the newest run of each, from levels.csv) and every measured request
(setup_login is left out of the tables but its errors are reported), it computes from the .jtl:
    samples, average, p50, p95, p99 and max response time, throughput (requests per second over the level's
    wall-clock time), and error rate.
Evidence for the bottleneck discussion, per level:
    the busiest containers (peak and mean CPU from <name>_stats.csv),
    apply/event: the highest Kafka consumer lag and how long the workers needed to catch up (<name>_lag.txt),
    assistant: the per-stage time of the traced requests in that time window (MongoDB `traces`), if reachable.

Writes summary.md, summary.csv, avg_response_time.png (average response time against concurrency, the graph the
lab asks for), crud_throughput_errors.png and assistant_latency.png.
"""
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "jmeter" / "results"
CRUD = ["login", "job_search", "apply", "event"]
LABELS = {"login": ["login"], "job_search": ["job_search"], "apply": ["apply"],
          "event": ["event_search", "event_register"], "assistant": ["assistant_chat"]}
STAGES = ("queue_wait", "model_inference", "tool_execution", "database", "other")
# categorical palette, fixed order (validated: dataviz validate_palette.js, light mode); marker shape is the
# second encoding, and the legend names every line
COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]
MARKERS = ["o", "s", "^", "D", "v"]


def pct(values, q):
    """Nearest-rank percentile (the same definition JMeter's dashboard uses)."""
    if not values:
        return 0.0
    values = sorted(values)
    rank = max(1, int(-(-q * len(values) // 100)))  # ceil(q/100 * n)
    return float(values[min(rank, len(values)) - 1])


def levels():
    path = RESULTS / "levels.csv"
    if not path.exists():
        raise SystemExit("no jmeter/results/levels.csv yet: run jmeter/run.sh first")
    newest = {}
    with open(path) as f:
        for row in csv.DictReader(f):
            newest[(row["plan"], int(row["users"]))] = row  # later rows replace earlier runs of the same level
    return newest


def read_jtl(path):
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        return list(csv.DictReader(f))


def stats_for(rows, label):
    rows = [r for r in rows if r.get("label") == label]
    if not rows:
        return None
    elapsed = [int(r["elapsed"]) for r in rows]
    starts = [int(r["timeStamp"]) for r in rows]
    ends = [int(r["timeStamp"]) + int(r["elapsed"]) for r in rows]
    span = max(1, max(ends) - min(starts)) / 1000
    errors = [r for r in rows if r["success"].lower() != "true"]
    reasons = defaultdict(int)
    for r in errors:
        reasons[f"{r['responseCode']} {r.get('failureMessage') or r.get('responseMessage') or ''}".strip()[:90]] += 1
    return {"samples": len(rows), "avg": statistics.fmean(elapsed), "p50": pct(elapsed, 50), "p95": pct(elapsed, 95),
            "p99": pct(elapsed, 99), "max": max(elapsed), "throughput": len(rows) / span,
            "error_pct": 100 * len(errors) / len(rows), "errors": dict(sorted(reasons.items(), key=lambda x: -x[1])[:3])}


def busiest(name, top=3):
    path = RESULTS / f"{name}_stats.csv"
    if not path.exists():
        return []
    cpu = defaultdict(list)
    with open(path) as f:
        for row in csv.DictReader(f):
            try:
                cpu[row["container"]].append(float(row["cpu"].rstrip("%")))
            except (KeyError, ValueError, AttributeError):
                continue
    ranked = sorted(cpu.items(), key=lambda kv: -max(kv[1]))[:top]
    return [(c, max(v), statistics.fmean(v)) for c, v in ranked]


def lag(name):
    """Highest total lag of the worker groups seen in one snapshot, per group."""
    path = RESULTS / f"{name}_lag.txt"
    if not path.exists():
        return {}
    peak, current = defaultdict(int), defaultdict(int)

    def close():
        for g, v in current.items():
            peak[g] = max(peak[g], v)
        current.clear()

    for line in path.read_text().splitlines():
        if line.startswith("#"):
            close()
            continue
        parts = line.split()
        if len(parts) >= 6 and parts[0] != "GROUP" and parts[5].isdigit():
            current[parts[0]] += int(parts[5])
    close()
    return dict(peak)


def assistant_stages(start, end):
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        from datetime import datetime, timezone

        from _live import database
        db = database()
        window = {"kind": "chat", "at": {"$gte": datetime.fromtimestamp(start, timezone.utc),
                                         "$lte": datetime.fromtimestamp(end + 5, timezone.utc)}}
        traces = list(db.traces.find(window, {"stages": 1, "status": 1, "error": 1, "model_calls": 1, "total_ms": 1}))
    except Exception as exc:  # noqa: BLE001 - the stage table is extra evidence, not required
        return {"error": f"traces not read ({type(exc).__name__}: {exc})"}
    if not traces:
        return {"error": "no traces in this time window"}
    out = {"traces": len(traces), "failed": sum(t.get("status") != "ok" for t in traces),
           "model_calls": statistics.fmean(t.get("model_calls") or 0 for t in traces),
           "total": statistics.fmean(t.get("total_ms") or 0 for t in traces)}
    for s in STAGES:
        out[s] = statistics.fmean((t.get("stages") or {}).get(s, 0) for t in traces)
    reasons = defaultdict(int)
    for t in traces:
        if t.get("status") != "ok":
            reasons[(t.get("error") or "?")[:70]] += 1
    out["reasons"] = dict(reasons)
    return out


def fmt(ms):
    return f"{ms:,.0f}"


def main():
    remote = "--remote" in sys.argv[1:]
    runs = levels()
    table, md = [], []
    md.append("# JMeter results (Lab 2, Part 5)\n")
    md.append("Generated by `jmeter/analyze.py` from the newest run of every level in `jmeter/results/`. "
              "Times in milliseconds; throughput in requests per second over the level's wall-clock time; "
              "every user sends its requests back to back (no think time).\n")
    if remote:
        md.append("**Remote target:** the run went to a remote deployment, so the per-level CPU, Kafka-lag and trace "
                  "evidence (sampled from the local Docker stack and MongoDB) is left out; it would describe the laptop, "
                  "not the system under test.\n")

    for plan in CRUD + ["assistant"]:
        plan_levels = sorted(u for (p, u) in runs if p == plan)
        if not plan_levels:
            continue
        md.append(f"\n## {plan}\n")
        md.append("| request | users | samples | avg | p50 | p95 | p99 | max | throughput (req/s) | errors |")
        md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        notes = []
        for users in plan_levels:
            run = runs[(plan, users)]
            name = f"{plan}_{users}"
            jtl = RESULTS / f"{name}.jtl"
            if not jtl.exists():
                notes.append(f"- {users} users: {jtl.name} missing")
                continue
            rows = read_jtl(jtl)
            for label in LABELS[plan]:
                s = stats_for(rows, label)
                if s is None:
                    continue
                table.append({"plan": plan, "request": label, "users": users, **{k: v for k, v in s.items() if k != "errors"}})
                md.append(f"| {label} | {users} | {s['samples']} | {fmt(s['avg'])} | {fmt(s['p50'])} | {fmt(s['p95'])} | "
                          f"{fmt(s['p99'])} | {fmt(s['max'])} | {s['throughput']:.1f} | {s['error_pct']:.1f}% |")
                if s["errors"]:
                    notes.append(f"- {users} users, {label} errors: " + "; ".join(f"{n} x `{r}`" for r, n in s["errors"].items()))
            setup = stats_for(rows, "setup_login")
            if setup and setup["error_pct"]:
                notes.append(f"- {users} users: setup_login failed for {setup['error_pct']:.1f}% of users "
                             "(their measured requests then fail as not logged in)")
            evidence = []
            hot = [] if remote else busiest(name)
            if hot:
                evidence.append("busiest containers (peak / mean CPU): " +
                                ", ".join(f"{c} {mx:.0f}% / {mean:.0f}%" for c, mx, mean in hot))
            peak = {} if remote else lag(name)
            if peak:
                drained = run.get("drained") or "?"
                evidence.append("highest consumer lag: " + (", ".join(f"{g} {v}" for g, v in sorted(peak.items()) if v) or "0")
                                + f"; workers caught up {drained} s after the last request")
            if plan == "assistant" and not remote:
                st = assistant_stages(int(run["start"]), int(run["end"]))
                if "error" in st:
                    evidence.append(st["error"])
                else:
                    evidence.append(f"{st['traces']} traces ({st['failed']} failed), {st['model_calls']:.1f} model calls "
                                    f"each, mean total {fmt(st['total'])} ms = " +
                                    ", ".join(f"{s} {fmt(st[s])}" for s in STAGES))
                    if st["reasons"]:
                        evidence.append("trace failures: " + "; ".join(f"{n} x {r}" for r, n in st["reasons"].items()))
            if evidence:
                notes.append(f"- {users} users: " + "; ".join(evidence))
        if notes:
            md.append("\nEvidence per level:\n")
            md += notes

    (RESULTS / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    if table:
        with open(RESULTS / "summary.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(table[0]))
            w.writeheader()
            w.writerows(table)
    print("\n".join(md))
    print(f"\nwrote {RESULTS.relative_to(ROOT)}/summary.md and summary.csv")
    plot(table)


def plot(table):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib is not installed, so no graphs: backend/venv/bin/pip install matplotlib")
        return

    def style(ax, title, ylabel, xlabel="concurrent users"):
        ax.set_title(title, loc="left", fontsize=12, color="#1a1a19")
        ax.set_xlabel(xlabel, color="#5f5e58")
        ax.set_ylabel(ylabel, color="#5f5e58")
        ax.grid(axis="y", color="#e6e5e0", linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#b9b8b0")
        ax.tick_params(colors="#5f5e58")

    crud = [r for r in table if r["plan"] in CRUD]
    series = [lab for p in CRUD for lab in LABELS[p] if any(r["request"] == lab for r in crud)]

    def lines(ax, key):
        for i, lab in enumerate(series):
            pts = sorted((r["users"], r[key]) for r in crud if r["request"] == lab)
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=COLORS[i], marker=MARKERS[i], markersize=7,
                    linewidth=2, label=lab)
        ax.set_xticks(sorted({r["users"] for r in crud}))

    if crud:
        fig, ax = plt.subplots(figsize=(8, 5))
        lines(ax, "avg")
        style(ax, "Average response time vs concurrency (CRUD endpoints)", "average response time (ms)")
        ax.legend(frameon=False)
        fig.tight_layout()
        fig.savefig(RESULTS / "avg_response_time.png", dpi=150)
        plt.close(fig)

        fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.5))
        lines(a1, "throughput")
        style(a1, "Throughput", "requests per second")
        lines(a2, "error_pct")
        style(a2, "Error rate", "errors (%)")
        a1.legend(frameon=False)
        fig.tight_layout()
        fig.savefig(RESULTS / "crud_throughput_errors.png", dpi=150)
        plt.close(fig)
        print("wrote avg_response_time.png and crud_throughput_errors.png")

    asst = sorted((r for r in table if r["plan"] == "assistant"), key=lambda r: r["users"])
    if asst:
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.5))
        users = [r["users"] for r in asst]
        for i, key in enumerate(["p50", "p95", "p99"]):
            a1.plot(users, [r[key] / 1000 for r in asst], color=COLORS[i], marker=MARKERS[i], markersize=7,
                    linewidth=2, label=key)
        a1.set_xticks(users)
        style(a1, "Assistant chat latency", "seconds")
        a1.legend(frameon=False)
        a2.bar([str(u) for u in users], [r["error_pct"] for r in asst], color=COLORS[0], width=0.5)
        for x, r in zip([str(u) for u in users], asst):
            a2.annotate(f"{r['error_pct']:.0f}%", (x, r["error_pct"]), ha="center", va="bottom", fontsize=9,
                        color="#1a1a19", xytext=(0, 3), textcoords="offset points")
        style(a2, "Assistant chat error rate", "errors (%)")
        fig.tight_layout()
        fig.savefig(RESULTS / "assistant_latency.png", dpi=150)
        plt.close(fig)
        print("wrote assistant_latency.png")


if __name__ == "__main__":
    main()
