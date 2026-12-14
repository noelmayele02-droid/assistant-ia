"""Command-line interface for FlowPilot."""

from __future__ import annotations

import argparse
import json
import sys

from flowpilot.engine import WorkflowEngine, WorkflowError, load_workflow


def main() -> None:
    parser = argparse.ArgumentParser(prog="flowpilot", description="Run safe declarative workflows.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "run"):
        command = commands.add_parser(name)
        command.add_argument("workflow", help="Path to a workflow JSON file")
        if name == "run":
            command.add_argument("--dry-run", action="store_true", help="Show planned HTTP actions without sending them")

    args = parser.parse_args()
    try:
        workflow = load_workflow(args.workflow)
        engine = WorkflowEngine()
        engine.validate(workflow)
        if args.command == "validate":
            print(f"Valid workflow: {workflow['name']}")
            return
        result = engine.run(workflow, dry_run=args.dry_run)
        print(json.dumps({
            "workflow": result.workflow,
            "status": result.status,
            "steps_completed": result.steps_completed,
            "logs": result.logs,
            "context": result.context,
        }, indent=2, ensure_ascii=False))
    except WorkflowError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
