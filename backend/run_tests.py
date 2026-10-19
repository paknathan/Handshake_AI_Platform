from agent import run_assistant

STUDENT = 2

def run(label, message, conversation):
    print(f"\n{'=' * 70}\n{label}\nUSER: {message}")
    reply = run_assistant(message, conversation, student_id=STUDENT)
    print(f"ASSISTANT: {reply}")

conv1 = []
run("Test 1: internship in my city", "Find an internship in my city.", conv1)
run("Test 2: remote data science internship", "Find a remote data science internship.", [])
run("Test 3: event for CS students next month", "Find an event for computer science students next month.", [])
run("Test 4: follow-up (same conversation as test 1)", "Make it closer or higher paying.", conv1)
run("Test 5: absent from seed data", "Find me a job at Google.", [])