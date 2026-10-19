import subprocess
import time
from datetime import datetime

from agent import run_assistant
from model_client import OLLAMA_MODEL

STUDENT = 2

def now():
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")

def git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"

def run(label, message, conversation):
    print(f"\n{'=' * 70}\n[{now()}] START {label}\nUSER: {message}")
    t0 = time.perf_counter()
    reply = run_assistant(message, conversation, student_id=STUDENT)
    print(f"ASSISTANT: {reply}")
    print(f"[{now()}] END {label} ({time.perf_counter() - t0:.1f}s)")

print(f"\n##### Part B run | {now()} | model={OLLAMA_MODEL} | student_id={STUDENT} | commit={git_commit()} #####")

conv1 = []
run("Test 1: internship in my city", "Find an internship in my city.", conv1)
run("Test 2: remote data science internship", "Find a remote data science internship.", [])
run("Test 3: event for CS students next month", "Find an event for computer science students next month.", [])
run("Test 4: follow-up (same conversation as test 1)", "Make it closer or higher paying.", conv1)
run("Test 5: absent from seed data", "Find me a job at Google.", [])