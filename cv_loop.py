#!/usr/bin/env python3
"""
CV Building Loop — Claude (thinker/architect) → Codex (organiser) → Devin (debugger)
Every 5 minutes, checks if tasks are done.
Configurable via cv_config.json in the same directory.
"""

import json
import os
import sys
import time
import requests
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(SCRIPT_DIR, "cv_config.json")
PLAN_FILE = os.path.join(SCRIPT_DIR, "cv_building_plan.html")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "output")


def load_config():
    if not os.path.exists(CONFIG_FILE):
        print(f"Config file not found: {CONFIG_FILE}")
        sys.exit(1)
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def load_plan():
    with open(PLAN_FILE, "r", encoding="utf-8") as f:
        return f.read()


def invoke_ai(endpoint, api_key, model, prompt, role="ai"):
    """Send a prompt to an AI endpoint and return the response."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4096,
    }
    try:
        resp = requests.post(endpoint, headers=headers, json=body, timeout=120)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        print(f"  [{role}] Error: {e}")
        return None


def check_done(endpoint, api_key, model):
    """Ask the AI if the task is complete."""
    prompt = (
        "Is the task complete? Reply with 'done' if the CV is ready, "
        "or 'not done' if it needs more work."
    )
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 100,
    }
    try:
        resp = requests.post(endpoint, headers=headers, json=body, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"].lower()
        return "done" in content or "complete" in content or "finished" in content or "yes" in content
    except Exception as e:
        print(f"  [Check] Error: {e}")
        return False


def save_file(filepath, content):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)


def main():
    config = load_config()
    plan_content = load_plan()

    interval = config.get("interval_seconds", 300)
    max_iterations = config.get("max_iterations", 10)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    claude = config["claude"]
    codex = config["codex"]
    devin = config["devin"]

    # Claude = thinker & architect — reviews the plan and designs the approach
    claude_prompt = f"""You are the thinker and architect. Review the CV Building Plan and design the approach for each cluster.

{plan_content}

For each cluster, identify:
1. The best skills and experience to emphasise
2. Any gaps that need addressing
3. The most relevant job listings to target
4. The architecture of the CV — how experience flows from role to role

Output a design summary for each cluster."""

    # Codex = organiser — structures the CV based on Claude's design
    codex_prompt = f"""You are the organiser. Based on the architect's design, structure a 2-page CV for each cluster.

{plan_content}

Tailoring rules:
1. Put the three requirements the listing names first at the top of the CV, in the listing's own words.
2. Write each bullet as action, scale and result.
3. Give one example for every essential criterion.
4. Describe teaching as designing and delivering learning.
5. Describe the university research and teaching experience (2017-2020, 2021-2023) as a multi-year research project.
6. Name tools and methods exactly.
7. State local authority and alternative provision experience explicitly.
8. Address the role family's likely gap in the supporting statement.

Organise the CV so it flows logically from profile to experience to supporting statement."""

    # Devin = debugger — checks for contradictions, gaps, and inconsistencies
    devin_prompt = f"""You are the debugger. Review the structured CV for each cluster and check for:
1. Contradictions between different CVs (same person, different qualifications)
2. Gaps that are not addressed
3. Inconsistencies in experience or dates
4. Missing criteria that should be present
5. Bullets that are not action, scale, result
6. Tools and methods that are not named exactly
7. Experience that is not stated explicitly where needed

Output the debugged CV for each cluster, with all issues fixed."""

    check_prompt = "Is the task complete? Reply with 'done' if the CV is ready, or 'not done' if it needs more work."

    iteration = 0
    all_done = False

    print("=" * 40)
    print("CV Building Loop — Starting")
    print("Claude (thinker/architect) → Codex (organiser) → Devin (debugger)")
    print(f"Interval: {interval} seconds ({interval / 60} minutes)")
    print(f"Max iterations: {max_iterations if max_iterations > 0 else 'unlimited'}")
    print("=" * 40)

    while not all_done:
        iteration += 1
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"\n[{timestamp}] Iteration {iteration}")

        # 1. Claude: Think & Architect
        print("  [1/3] Claude — Thinking & Architecting...")
        claude_result = invoke_ai(claude["endpoint"], claude["api_key"], claude["model"], claude_prompt, "claude")
        if claude_result:
            claude_file = os.path.join(OUTPUT_DIR, f"claude_design_{iteration}.md")
            save_file(claude_file, claude_result)
            print(f"    → Saved: {claude_file}")
        else:
            print("    → Failed")

        # 2. Codex: Organise
        print("  [2/3] Codex — Organising CV...")
        codex_result = invoke_ai(codex["endpoint"], codex["api_key"], codex["model"], codex_prompt, "codex")
        if codex_result:
            codex_file = os.path.join(OUTPUT_DIR, f"codex_cv_{iteration}.md")
            save_file(codex_file, codex_result)
            print(f"    → Saved: {codex_file}")
        else:
            print("    → Failed")

        # 3. Devin: Debug
        print("  [3/3] Devin — Debugging CV...")
        devin_result = invoke_ai(devin["endpoint"], devin["api_key"], devin["model"], devin_prompt, "devin")
        if devin_result:
            devin_file = os.path.join(OUTPUT_DIR, f"devin_cv_{iteration}.md")
            save_file(devin_file, devin_result)
            print(f"    → Saved: {devin_file}")
        else:
            print("    → Failed")

        # 4. Check if done
        print("  [Check] Asking AIs if tasks are done...")
        claude_done = check_done(claude["endpoint"], claude["api_key"], claude["model"])
        codex_done = check_done(codex["endpoint"], codex["api_key"], codex["model"])
        devin_done = check_done(devin["endpoint"], devin["api_key"], devin["model"])

        print(f"  [Check] Claude: {'DONE' if claude_done else 'not done'}")
        print(f"  [Check] Codex: {'DONE' if codex_done else 'not done'}")
        print(f"  [Check] Devin: {'DONE' if devin_done else 'not done'}")

        if claude_done and codex_done and devin_done:
            all_done = True
            print("=" * 40)
            print("All tasks complete! Final CVs saved.")
            print("=" * 40)
            break

        if max_iterations > 0 and iteration >= max_iterations:
            print("=" * 40)
            print(f"Max iterations reached ({max_iterations}). Stopping.")
            print("=" * 40)
            break

        print(f"  [Wait] Sleeping for {interval} seconds ({interval / 60} minutes)...")
        time.sleep(interval)

    print(f"Loop finished at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    main()