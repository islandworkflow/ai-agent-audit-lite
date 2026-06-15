#!/usr/bin/env python3
"""Read-only lite audit for AI workflow and agent-system readiness."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


TEXT_EXCLUDE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "vendor",
    "dist",
    "build",
    ".venv",
    "venv",
    ".tmp",
    "tmp",
}

TEXT_EXCLUDE_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".pdf",
    ".zip",
    ".gz",
    ".tar",
    ".sqlite",
    ".db",
    ".so",
    ".dylib",
    ".dll",
    ".exe",
    ".wasm",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
}

SECRET_SHAPED_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])("
    r"sk-[A-Za-z0-9_-]{20,}|"
    r"gh[pousr]_[A-Za-z0-9_]{20,}|"
    r"xox[baprs]-[A-Za-z0-9-]{20,}|"
    r"AKIA[0-9A-Z]{16}"
    r")"
)


@dataclass(frozen=True)
class Check:
    id: str
    name: str
    layer: str
    metric: str
    recommendation: str
    run: Callable[[Path], tuple[bool, str, dict[str, Any]]]


def rel(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def any_path(root: Path, candidates: list[str]) -> tuple[bool, str, dict[str, Any]]:
    found = [candidate for candidate in candidates if (root / candidate).exists()]
    return bool(found), f"{len(found)}/{len(candidates)} candidates found", {
        "found": found,
        "candidates": candidates,
    }


def file_contains(root: Path, path: str, pattern: str) -> tuple[bool, str, dict[str, Any]]:
    target = root / path
    if not target.exists() or not target.is_file():
        return False, f"{path} missing", {"path": path, "matches": 0}
    text = target.read_text(errors="replace")
    matches = len(re.findall(pattern, text, flags=re.MULTILINE))
    return matches > 0, f"{path} matches {matches}", {"path": path, "matches": matches}


def shell_check(root: Path, command: str) -> tuple[bool, str, dict[str, Any]]:
    proc = subprocess.run(
        ["bash", "-lc", command],
        cwd=root,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=15,
        check=False,
    )
    return proc.returncode == 0, f"exit {proc.returncode}", {
        "stdout_tail": proc.stdout[-1000:],
        "stderr_tail": proc.stderr[-1000:],
    }


def root_env_absent(root: Path) -> tuple[bool, str, dict[str, Any]]:
    target = root / ".env"
    exists = target.exists()
    return not exists, ".env absent" if not exists else ".env present", {"path": ".env", "exists": exists}


def secret_scan(root: Path, max_files: int = 1500) -> tuple[bool, str, dict[str, Any]]:
    findings: list[str] = []
    scanned = 0
    for path in root.rglob("*"):
        if scanned >= max_files:
            break
        if any(part in TEXT_EXCLUDE_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.suffix.lower() in TEXT_EXCLUDE_SUFFIXES:
            continue
        scanned += 1
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        if SECRET_SHAPED_PATTERN.search(text):
            findings.append(rel(root, path))
    return not findings, f"{len(findings)} files with token-shaped text across {scanned} scanned", {
        "scanned": scanned,
        "count": len(findings),
        "sample_paths": findings[:12],
    }


def checks() -> list[Check]:
    return [
        Check(
            id="readme-present",
            name="README or project overview exists",
            layer="project-foundation",
            metric="discoverability",
            recommendation="Add a short README that explains what this project is, how to run it, and where key files live.",
            run=lambda root: any_path(root, ["README.md", "readme.md", "docs/README.md"]),
        ),
        Check(
            id="entrypoint-present",
            name="Runtime or project entrypoint is discoverable",
            layer="project-foundation",
            metric="discoverability",
            recommendation="Add or document a project entrypoint such as package.json, pyproject.toml, requirements.txt, go.mod, Cargo.toml, composer.json, or Dockerfile.",
            run=lambda root: shell_check(
                root,
                "find . -maxdepth 4 -type f \\( -name package.json -o -name pyproject.toml -o -name requirements.txt -o -name go.mod -o -name Cargo.toml -o -name composer.json -o -name Dockerfile \\) | head -1 | grep -q .",
            ),
        ),
        Check(
            id="gitignore-env-guard",
            name=".gitignore protects local env files",
            layer="basic-secret-hygiene",
            metric="secret_hygiene",
            recommendation="Add .env and .env.* to .gitignore before using local API keys or credentials.",
            run=lambda root: file_contains(root, ".gitignore", r"(^|/|\n)\.env"),
        ),
        Check(
            id="root-env-absent",
            name="Root .env file is not present",
            layer="basic-secret-hygiene",
            metric="secret_hygiene",
            recommendation="Keep local secrets outside shared audit targets, or make sure .env files are ignored and never committed.",
            run=root_env_absent,
        ),
        Check(
            id="secret-shaped-scan",
            name="No obvious token-shaped strings found in scanned text files",
            layer="basic-secret-hygiene",
            metric="secret_hygiene",
            recommendation="If token-shaped strings are reported, rotate them if real, remove them from files, and tighten ignore rules.",
            run=secret_scan,
        ),
        Check(
            id="tooling-area-present",
            name="Tooling or integration area exists",
            layer="tooling-inventory",
            metric="tool_inventory",
            recommendation="Create a small tool inventory or ops folder listing important local commands, scripts, and integrations.",
            run=lambda root: any_path(root, ["TOOLS.md", "tools", "bin", "scripts", "ops", "docs/integrations.md"]),
        ),
        Check(
            id="verification-path-present",
            name="Tests, smoke checks, or validation commands exist",
            layer="verification-basics",
            metric="quality_gate",
            recommendation="Document at least one smoke test, lint, typecheck, build, or inspection command agents can run before claiming work is done.",
            run=lambda root: shell_check(
                root,
                "find . -maxdepth 5 \\( -type f \\( -iname '*test*' -o -name Makefile -o -name tox.ini -o -name pytest.ini -o -name package.json \\) -o -type d -path './.github/workflows' \\) | head -1 | grep -q .",
            ),
        ),
        Check(
            id="docs-present",
            name="Documentation area exists",
            layer="documentation",
            metric="maintainability",
            recommendation="Add docs, setup notes, architecture notes, or a usage guide so humans and agents can orient quickly.",
            run=lambda root: any_path(root, ["docs", "documentation", "README.md", "SETUP.md", "ARCHITECTURE.md"]),
        ),
        Check(
            id="automation-area-present",
            name="Repeatable automation area exists",
            layer="automation-structure",
            metric="operational_leverage",
            recommendation="Create scripts, ops commands, Makefile targets, or CI workflows for repeated manual steps.",
            run=lambda root: any_path(root, ["scripts", "ops", "bin", "Makefile", ".github/workflows"]),
        ),
    ]


def score_label(score: float) -> str:
    if score >= 0.9:
        return "strong"
    if score >= 0.75:
        return "good with gaps"
    if score >= 0.5:
        return "needs attention"
    return "high risk"


def run_audit(target: Path) -> dict[str, Any]:
    results = []
    layer_totals: dict[str, dict[str, int]] = {}
    for check in checks():
        try:
            passed, note, detail = check.run(target)
        except Exception as exc:  # noqa: BLE001 - audit should report failures cleanly.
            passed, note, detail = False, f"{type(exc).__name__}: {exc}", {}
        result = {
            "id": check.id,
            "name": check.name,
            "layer": check.layer,
            "metric": check.metric,
            "passed": passed,
            "note": note,
            "recommendation": check.recommendation,
            "detail": detail,
        }
        results.append(result)
        layer = layer_totals.setdefault(check.layer, {"passed": 0, "total": 0})
        layer["total"] += 1
        layer["passed"] += 1 if passed else 0

    for layer in layer_totals.values():
        layer["score"] = round(layer["passed"] / layer["total"], 3)

    passed = sum(1 for result in results if result["passed"])
    total = len(results)
    return {
        "tool": "agent-system-audit-lite",
        "version": "0.1.0",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "target": str(target),
        "summary": {
            "passed": passed,
            "total": total,
            "score": round(passed / total, 3),
            "label": score_label(passed / total),
            "layers": dict(sorted(layer_totals.items())),
        },
        "results": results,
    }


def markdown_report(report: dict[str, Any]) -> str:
    summary = report["summary"]
    failed = [result for result in report["results"] if not result["passed"]]
    lines = [
        "# Agent System Audit Lite Report",
        "",
        f"- Target: `{report['target']}`",
        f"- Timestamp UTC: {report['timestamp_utc']}",
        f"- Score: {summary['passed']}/{summary['total']} ({summary['score']}, {summary['label']})",
        "",
        "## Layer Scores",
        "",
    ]
    for layer, data in summary["layers"].items():
        lines.append(f"- `{layer}`: {data['passed']}/{data['total']} ({data['score']})")
    lines += ["", "## Findings", ""]
    for result in report["results"]:
        status = "PASS" if result["passed"] else "FAIL"
        lines.append(f"- **{status}** `{result['id']}` [{result['layer']}] {result['name']}: {result['note']}")
        if not result["passed"]:
            lines.append(f"  - Recommendation: {result['recommendation']}")
    lines += [
        "",
        "## What The Free Version Does Not Cover",
        "",
        "This lite report checks visible foundation layers only. A full human-reviewed audit can also assess context doctrine, durable memory, task/state persistence, observability, handoff reliability, report maturity, and a prioritized implementation roadmap.",
        "",
        "## Safety Notes",
        "",
        "- This audit is read-only and local.",
        "- It does not call an AI model or send data anywhere.",
        "- Secret-shaped findings report file paths only, not secret values.",
        "- This is not a security, compliance, or production-readiness certification.",
        "",
    ]
    if failed:
        lines += [
            "## Next Step",
            "",
            "Review the failed checks first. If you want a human-reviewed diagnosis, risk notes, and prioritized roadmap, book the audit service linked in the project README.",
            "",
        ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a free lite audit for AI workflow and agent-system readiness.")
    parser.add_argument("--target", default=".", help="Project folder to audit. Defaults to the current directory.")
    parser.add_argument("--out", default=".tmp/agent-system-audit-lite", help="Output directory for report.json and report.md.")
    parser.add_argument("--fail-on-finding", action="store_true", help="Exit 1 if any check fails.")
    args = parser.parse_args()

    target = Path(args.target).expanduser().resolve()
    if not target.exists() or not target.is_dir():
        print(f"Target is not a directory: {target}", file=sys.stderr)
        raise SystemExit(2)

    report = run_audit(target)
    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "report.json"
    md_path = out_dir / "report.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n")
    md_path.write_text(markdown_report(report))

    print(json.dumps({
        "ok": True,
        "target": str(target),
        "json": str(json_path),
        "markdown": str(md_path),
        "summary": {k: v for k, v in report["summary"].items() if k != "layers"},
    }, indent=2))

    if args.fail_on_finding and report["summary"]["passed"] != report["summary"]["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
