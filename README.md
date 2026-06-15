# Agent System Audit Lite

A free, read-only self-check for AI workflow and agent-system readiness.

This tool scans a local project folder for basic operating layers that make AI-assisted work easier to resume, verify, and keep safe. It is intentionally small, local-only, and dependency-free.

## What It Checks

The lite version checks six visible foundation layers:

- Project foundation: README and discoverable project entrypoints
- Basic secret hygiene: `.gitignore` env guards, no root `.env`, and obvious token-shaped text scan
- Tooling inventory: `tools`, `bin`, `scripts`, `ops`, or integration notes
- Verification basics: tests, smoke checks, CI, Makefile, or documented validation commands
- Documentation presence: docs, setup notes, architecture notes, or usage guide
- Automation structure: repeatable scripts/workflows instead of only manual process

## What It Does Not Check

The full paid audit covers deeper operational layers that usually need human review:

- Context doctrine and agent instructions
- Durable memory architecture
- Task/state persistence
- Observability, evidence, and run traces
- Handoff and multi-agent coordination
- Client-facing report quality
- Before/after improvement planning
- Human-reviewed prioritization and false-positive cleanup

## Quick Start

```bash
python3 audit_lite.py --target /path/to/project
```

Write reports to a folder:

```bash
python3 audit_lite.py --target /path/to/project --out reports
```

The command writes:

- `report.json`
- `report.md`

## Try The Examples

```bash
python3 audit_lite.py --target examples/healthy-workspace --out .tmp/healthy
python3 audit_lite.py --target examples/messy-workspace --out .tmp/messy
```

## Human-Reviewed Audit

Want a deeper review? This free tool checks basic agent readiness. For a human-reviewed audit with prioritized findings, risk notes, and a practical improvement roadmap for your AI workflow, agent system, or automation setup, book the Agent System Audit on Fiverr:

[Book the Agent System Audit on Fiverr](https://www.fiverr.com/s/akr8ara)

## Safety

- This tool is read-only.
- It does not call an AI model.
- It does not send data anywhere.
- It does not edit, install, delete, or upload files.
- It reports paths for secret-shaped findings, not secret values.
- It is not a security audit, compliance audit, or guarantee of production readiness.

## Requirements

- Python 3.10+
- No third-party packages

## License

MIT
