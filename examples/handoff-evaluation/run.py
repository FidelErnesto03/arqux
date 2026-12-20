"""Exercise an ArqUX handoff in an isolated temporary workspace."""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


VERSION = "1.0.0.post3"
REASON = "Keep the CSV layout because the importer reads amount from column 3."


def arqux(directory, actor, role, *arguments):
    env = {key: value for key, value in os.environ.items()
           if not key.upper().startswith("ARQUX_")}
    env.update(ARQUX_AGENT_ID=actor, ARQUX_AGENT_ROLE=role)
    return subprocess.run(
        [sys.executable, "-m", "arqux", *arguments],
        cwd=directory, env=env, text=True, capture_output=True,
        timeout=30, check=False,
    )


def succeeded(result):
    if result.returncode or result.stdout.startswith("OUT-ERROR"):
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return result.stdout


def json_field(output, field):
    prefix = f" {field}="
    return json.JSONDecoder().raw_decode(output.split(prefix, 1)[1])[0]


def verify(condition, name):
    if not condition:
        raise RuntimeError(f"FAIL {name}")
    print(f"PASS {name}")


def main():
    with tempfile.TemporaryDirectory(prefix="arqux-handoff-") as directory:
        workspace = Path(directory)
        project = workspace / "orders"
        project.mkdir()
        version = succeeded(arqux(workspace, "alfred", "governor", "--version")).strip()
        if version != f"arqux {VERSION}":
            raise RuntimeError(f"Install arqux=={VERSION} to reproduce this check. Found {version!r}.")
        print(version)

        succeeded(arqux(workspace, "alfred", "governor", "init"))
        succeeded(arqux(project, "alfred", "governor", "project", "init", "name=orders"))
        succeeded(arqux(project, "alfred", "governor", "call", "session.context.set",
                        "project=orders", "scope=WATCH"))
        transfer = (
            f'target_agent:"jarvis", summary:"{REASON}", blps:"", tasks:""'
        )
        succeeded(arqux(project, "alfred", "governor", "call", "session.handoff",
                        "target_agent=jarvis", f"content={transfer}"))

        def read_handoff():
            output = succeeded(arqux(project, "jarvis", "executor", "call", "cortex.read",
                                     "path=.arqux/brain.cortex", "section=7"))
            entries = json_field(output, "sections")[0]["entries"]
            return next(entry["value"] for entry in entries
                        if entry["sigil"] == "HND" and entry["name"] == "jarvis")

        received = read_handoff()
        verify(received["summary"] == REASON and received["project"] == "orders"
               and received["to"] == "jarvis", "decision_reason_recovered")
        verify(received["from"].casefold() == "alfred", "handoff_author_preserved")

        def event_ids():
            output = succeeded(arqux(project, "heimdall", "auditor", "call", "evidence.list"))
            return re.search(r"\bevents=(E-[0-9]+)\b", output).group(1)

        event_id = event_ids()
        output = succeeded(arqux(project, "heimdall", "auditor", "call", "evidence.read",
                                 f"event_id={event_id}"))
        event = json_field(output, "event")
        verify(event["id"] == event_id and event["kind"] == "session_handoff"
               and event["agent"].casefold() == "alfred" and "to=jarvis" in event["payload"],
               "handoff_event_reviewable")

        rejected = arqux(project, "heimdall", "auditor", "call", "session.handoff",
                         "target_agent=jarvis")
        verify(rejected.returncode != 0 and "PERMISSION_DENIED" in rejected.stdout
               and read_handoff() == received and event_ids() == event_id,
               "auditor_write_denied")


if __name__ == "__main__":
    main()
