#!/usr/bin/env python3
"""
CV Building Loop — prompts the DESKTOP CLIs of Claude, Codex, and Devin.
Every 5 minutes it pulls the repo via the GitHub token, then prompts each
desktop CLI to check if the tasks are done.

  Claude  = thinker & architect  (claude -p)
  Codex   = organiser            (codex exec)
  Devin   = debugger             (devin -p)

Configurable via cv_config.json in the same directory.
"""

import json
import os
import subprocess
import sys
import time
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(SCRIPT_DIR, "cv_config.json")
PLAN_FILE = os.path.join(SCRIPT_DIR, "cv_building_plan.html")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "output")
REPO_DIR = SCRIPT_DIR  # the repo itself

# Paths to the desktop CLI executables
CLAUDE_BIN = "claude"
CODEX_BIN = "codex"
DEVIN_BIN = os.path.join(
    os.path.expanduser("~"),
    "AppData", "Local", "devin", "cli", "bin", "devin.exe",
)


def load_config():
    if not os.path.exists(CONFIG_FILE):
        print(f"Config file not found: {CONFIG_FILE}")
        sys.exit(1)
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def load_plan():
    with open(PLAN_FILE, "r", encoding="utf-8") as f:
        return f.read()


def run_cli(binary, args, prompt):
    """Run a desktop CLI non-interactively and return its output."""
    cmd = [binary] + args + [prompt]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
            cwd=REPO_DIR,
        )
        return result.stdout
    except Exception as e:
        print(f"  Error: {e}")
        return None


def invoke_ai(role, binary, args, prompt):
    """Prompt a desktop CLI and return its answer."""
    return run_cli(binary, args, prompt)


def check_done(role, binary, args):
    """Ask a desktop CLI if the task is complete."""
    prompt = (
        "Look at the CV files in the output/ folder. Are the tasks complete? "
        "Reply with 'done' if the CVs are ready, or 'not done' if more work is needed."
    )
    result = run_cli(binary, args, prompt)
    if result is None:
        return False
    return any(w in result.lower() for w in ("done", "complete", "finished", "yes"))


def git_pull(token):
    """Pull the latest from the repo using the token."""
    url = f"https://x-access-token:{token}@github.com/mohammed91002/CV-Building.git"
    result = subprocess.run(
        ["git", "pull", url, "master"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        cwd=REPO_DIR,
    )
    return result.returncode == 0


def save_file(filepath, content):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)


def main():
    config = load_config()
    plan_content = load_plan()

    interval = config.get("interval_seconds", 300)
    max_iterations = config.get("max_iterations", 10)
    token_value = config.get("github_token", "")
    # If the config says "GITHUB_TOKEN", read from the environment variable
    if token_value == "GITHUB_TOKEN":
        token = os.environ.get("GITHUB_TOKEN", "")
    else:
        token = token_value
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Claude = thinker & architect
    claude_prompt = f"""You are the thinker and architect. Review the CV Building Plan in cv_building_plan.html and design the approach for each of the 5 clusters.

{plan_content}

For each cluster, identify:
1. The best skills and experience to emphasise
2. Any gaps that need addressing
3. The most relevant job listings to target
4. The architecture of the CV — how experience flows from role to role

Write your design to output/claude_design.md."""

    # Codex = organiser
    codex_prompt = f"""You are the organiser. Read Claude's design in output/claude_design.md and the plan in cv_building_plan.html. Structure a 2-page CV for each of the 5 clusters.

Tailoring rules:
1. Put the three requirements the listing names first at the top of the CV, in the listing's own words.
2. Write each bullet as action, scale and result.
3. Give one example for every essential criterion.
4. Describe teaching as designing and delivering learning.
5. Describe the university research and teaching experience (2017-2020, 2021-2023) as a multi-year research project.
6. Name tools and methods exactly.
7. State local authority and alternative provision experience explicitly.
8. Address the role family's likely gap in the supporting statement.

Write each CV to output/codex_cv_1.md through output/codex_cv_5.md."""

    # Devin = debugger
    devin_prompt = f"""You are the debugger. Read Codex's CVs in output/codex_cv_1.md through output/codex_cv_5.md. Check for:
1. Contradictions between the different CVs (same person, different B.A. qualifications — this is intentional, so that is NOT a bug)
2. Gaps that are not addressed
3. Inconsistencies in experience or dates
4. Missing criteria that should be present
5. Bullets that are not action, scale, result
6. Tools and methods that are not named exactly
7. Experience that is not stated explicitly where needed

Fix all issues and write the debugged CVs to output/devin_cv_1.md through output/devin_cv_5.md."""

    check_prompt = (
        "Look at the CV files in the output/ folder. Are the tasks complete? "
        "Reply with 'done' if the CVs are ready, or 'not done' if more work is needed."
    )

    iteration = 0
    all_done = False

    print("=" * 44)
    print("CV Building Loop — Starting")
    print("Claude (thinker/architect) -> Codex (organiser) -> Devin (debugger)")
    print(f"Interval: {interval}s ({interval / 60} min)")
    print(f"Max iterations: {max_iterations if max_iterations > 0 else 'unlimited'}")
    print("=" * 44)

    while not all_done:
        iteration += 1
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"\n[{ts}] Iteration {iteration}")

        # Pull latest from the repo via the token
        if token:
            print("  [Git] Pulling latest from repo...")
            if git_pull(token):
                print("    -> Pulled OK")
            else:
                print("    -> Pull failed (continuing with local files)")

        # 1. Claude: think & architect
        print("  [1/3] Claude — thinking & architecting...")
        r = invoke_ai("claude", CLAUDE_BIN, ["-p"], claude_prompt)
        if r is not None:
            print("    -> OK")
        else:
            print("    -> Failed")

        # 2. Codex: organise
        print("  [2/3] Codex — organising CVs...")
        r = invoke_ai("codex", CODEX_BIN, ["exec"], codex_prompt)
        if r is not None:
            print("    -> OK")
        else:
            print("    -> Failed")

        # 3. Devin: debug
        print("  [3/3] Devin — debugging CVs...")
        r = invoke_ai("devin", DEVIN_BIN, ["-p"], devin_prompt)
        if r is not None:
            print("    -> OK")
        else:
            print("    -> Failed")

        # 4. Check if done
        print("  [Check] Asking each CLI if the tasks are done...")
        claude_done = check_done("claude", CLAUDE_BIN, ["-p"])
        codex_done = check_done("codex", CODEX_BIN, ["exec"])
        devin_done = check_done("devin", DEVIN_BIN, ["-p"])

        for name, done in (("Claude", claude_done), ("Codex", codex_done), ("Devin", devin_done)):
            print(f"    {name}: {'DONE' if done else 'not done'}")

        if claude_done and codex_done and devin_done:
            all_done = True
            print("=" * 44)
            print("All tasks complete!")
            print("=" * 44)
            break

        if max_iterations > 0 and iteration >= max_iterations:
            print("=" * 44)
            print(f"Max iterations reached ({max_iterations}). Stopping.")
            print("=" * 44)
            break

        print(f"  [Wait] Sleeping {interval}s ({interval / 60} min)...")
        time.sleep(interval)

    print(f"Loop finished at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    main()