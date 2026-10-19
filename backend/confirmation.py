# confirmation.py
import os

def confirm_action(tool_name: str, arguments: dict, auto_approve: bool = False) -> bool:
    """
    Confirmation gate for state-changing tools (Part C requirement).
    Returns True if approved, False if declined.
    """
    if auto_approve or os.getenv("AUTO_APPROVE_AI_ACTIONS", "false").lower() in ("true", "1", "yes"):
        return True

    # If running interactively or in a CLI test script, you can prompt the user:
    response = input(f"Assistant wants to execute '{tool_name}' with {arguments}. Approve? (y/n): ")
    if response.strip().lower() not in ("y", "yes"):
        return False

    # Default fallback if no interactive prompt is triggered
    return True