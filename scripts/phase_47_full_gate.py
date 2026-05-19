from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class StepResult:
    name: str
    command: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def output(self) -> str:
        text = "\n".join(part for part in [self.stdout, self.stderr] if part).strip()
        return text


def run_step(name: str, command: list[str]) -> StepResult:
    proc = subprocess.run(command, capture_output=True, text=True, check=False)
    return StepResult(
        name=name,
        command=command,
        returncode=proc.returncode,
        stdout=proc.stdout or "",
        stderr=proc.stderr or "",
    )


def classify_result(step: StepResult) -> str:
    output = step.output.lower()
    if step.returncode == 0:
        return "passed"
    if "docker" in output and ("daemon" in output or "pipe" in output or "api" in output):
        return "blocked_environment"
    if "could not translate host name \"postgres\"" in output:
        return "blocked_environment"
    if " skipped" in output and "failed" not in output:
        return "blocked_environment"
    return "failed"


def trim(text: str, max_chars: int = 6000) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n... [truncated]"


def main() -> int:
    started = datetime.now(timezone.utc)
    timestamp = started.strftime("%Y%m%d_%H%M%S")
    py = sys.executable

    steps: list[tuple[str, list[str]]] = [
        (
            "ruff_phase_47",
            [
                py,
                "-m",
                "ruff",
                "check",
                "market_ai/data/sources/source_router.py",
                "market_ai/data/sources/provider_catalog.py",
                "market_ai/data/sources/polygon_client.py",
                "market_ai/data/sources/tiingo_client.py",
                "market_ai/data/sources/eodhd_client.py",
                "market_ai/data/sources/rate_limit_manager.py",
                "services/api/routers/providers.py",
                "tests/unit/test_source_router_contract.py",
                "tests/unit/test_phase_47_provider_catalog.py",
            ],
        ),
        (
            "phase_47_unit",
            [
                py,
                "-m",
                "pytest",
                "-q",
                "tests/unit/test_source_router_contract.py",
                "tests/unit/test_phase_47_provider_catalog.py",
            ],
        ),
        ("integration_tests", [py, "-m", "pytest", "tests/integration", "-q"]),
        (
            "deep_health_check",
            [py, "-m", "pytest", "tests/integration/test_e2e_trading_flow.py", "-q"],
        ),
        (
            "integration_live_docker",
            [
                "docker",
                "compose",
                "-f",
                "docker-compose.integration.yml",
                "up",
                "--build",
                "--abort-on-container-exit",
                "--exit-code-from",
                "integration-tests",
                "integration-tests",
            ],
        ),
        ("project_health_full", [py, "scripts/project_health.py", "--scope", "full"]),
    ]

    results: list[StepResult] = []
    for name, command in steps:
        result = run_step(name, command)
        if name == "integration_live_docker" and classify_result(result) == "blocked_environment":
            retry = run_step(f"{name}_retry", command)
            results.append(result)
            results.append(retry)
            continue
        results.append(result)

    classifications = {r.name: classify_result(r) for r in results}
    overall = "passed"
    if any(v == "failed" for v in classifications.values()):
        overall = "failed"
    elif any(v == "blocked_environment" for v in classifications.values()):
        overall = "blocked_environment"

    artifact_dir = Path("docs/phases/artifacts")
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = artifact_dir / f"phase_47_full_gate_{timestamp}.md"

    lines: list[str] = []
    lines.append("# Phase 47 Full Gate Artifact")
    lines.append("")
    lines.append(f"Generated UTC: {started.isoformat()}")
    lines.append(f"Overall: {overall}")
    lines.append("")

    lines.append("## Step Summary")
    lines.append("")
    for r in results:
        lines.append(f"- {r.name}: {classifications[r.name]} (exit={r.returncode})")
    lines.append("")

    lines.append("## Command Output")
    lines.append("")
    for r in results:
        lines.append(f"### {r.name}")
        lines.append("")
        lines.append("Command:")
        lines.append("" + " ".join(r.command))
        lines.append("")
        lines.append("Output:")
        lines.append("```text")
        lines.append(trim(r.output or "<no output>"))
        lines.append("```")
        lines.append("")

    artifact_path.write_text("\n".join(lines), encoding="utf-8")

    print(f"Wrote artifact: {artifact_path}")
    print(f"Overall: {overall}")
    return 0 if overall == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
