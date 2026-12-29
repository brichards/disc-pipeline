"""Run Claude Code in headless mode as the agent of disc-identify."""

import json
import re
import shutil
import subprocess

from . import agent

DEFAULT_TIMEOUT = 1800

# The claude CLI gives the HTTP status in its envelope when a request got to the
# API. When a request did not get to the API, the message names the transport.
RETRYABLE_STATUSES = frozenset({401, 408, 429, 500, 502, 503, 504})
_UNREACHABLE = re.compile(
    r"unable to connect|connection (refused|reset|error)"
    r"|network is unreachable|temporary failure in name resolution",
    re.IGNORECASE,
)

# With no allowlist, a headless run stops at a permission prompt that nobody
# answers. The stage then waits with no end and does not fail.
ALLOWED_TOOLS = [
    "Skill",
    "Read",
    "Glob",
    "Grep",
    "Bash(ffmpeg:*)",
    "Bash(ffprobe:*)",
    "WebSearch",
    "WebFetch",
]

_TOOL_NOTES = """

Read the contact sheets with the Read tool. Run ffmpeg and ffprobe as a single
command with absolute paths: shell chaining like `cd somewhere && ffmpeg ...` is
refused by the permission allowlist. Return the plan as structured output."""


def available():
    return shutil.which("claude") is not None


def run(prompt, cwd, extra_dirs=(), timeout=DEFAULT_TIMEOUT, model=None):
    command = [
        "claude", "-p", prompt + _TOOL_NOTES,
        "--output-format", "json",
        "--json-schema", json.dumps(agent.PLAN_SCHEMA),
        "--allowedTools", *ALLOWED_TOOLS,
    ]
    for directory in extra_dirs:
        command += ["--add-dir", str(directory)]
    if model:
        command += ["--model", model]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            cwd=str(cwd),
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, "", agent.Failure(f"agent timed out after {timeout}s", True)

    if result.returncode != 0:
        try:
            envelope = json.loads(result.stdout)
        except json.JSONDecodeError:
            envelope = None
        detail = (result.stderr or "").strip()[:500]
        return None, result.stdout, _error_in(envelope) or agent.Failure(
            detail or f"agent exited {result.returncode}"
        )

    plan, failure = read_plan(result.stdout)
    return plan, result.stdout, failure


def read_plan(stdout):
    """With --json-schema, the claude CLI puts the validated object in
    `structured_output`. `result` holds only a prose summary of the plan.
    """
    try:
        envelope = json.loads(stdout)
    except json.JSONDecodeError:
        return None, agent.Failure("agent output was not JSON")

    failure = _error_in(envelope)
    if failure:
        return None, failure

    if isinstance(envelope, dict) and isinstance(envelope.get("structured_output"), dict):
        payload = envelope["structured_output"]
    else:
        payload = envelope.get("result", envelope) if isinstance(envelope, dict) else envelope

    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            return None, agent.Failure("agent result was not a JSON plan")

    if not isinstance(payload, dict) or "items" not in payload:
        return None, agent.Failure("agent plan had no items")

    return payload, None


def _error_in(envelope):
    """The claude CLI describes a failed run on stdout, whatever its exit code."""
    if not isinstance(envelope, dict) or not envelope.get("is_error"):
        return None
    message = str(envelope.get("result", "agent reported an error"))[:500]
    return agent.Failure(message, _is_retryable(envelope, message))


def _is_retryable(envelope, message):
    status = envelope.get("api_error_status")
    if isinstance(status, int):
        return status in RETRYABLE_STATUSES
    return bool(_UNREACHABLE.search(message))
