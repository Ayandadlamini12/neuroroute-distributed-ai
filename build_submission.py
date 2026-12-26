"""Build the Final Project submission ZIP archive (411221337_Final_Project.zip)."""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_ZIP = ROOT / "411221337_Final_Project.zip"

INCLUDE_FILES = [
    "README.md",
    "DEMO_GUIDE.md",
    "SPEAKER_NOTES.md",
    "SPEAKER_NOTES.pdf",
    "NeuroRoute_Demo_Presentation_v2.pptx",
    "requirements.txt",
    "pytest.ini",
    "Dockerfile",
    "docker-compose.yml",
    ".env.example",
    "411221337_Final_Report.pdf",
    ".vscode/settings.json",
    ".vscode/tasks.json",
    "src/__init__.py",
    "src/common/__init__.py",
    "src/common/lamport.py",
    "src/common/security.py",
    "src/common/ai_engine.py",
    "src/worker/__init__.py",
    "src/worker/app.py",
    "src/router/__init__.py",
    "src/router/scheduler.py",
    "src/gateway/__init__.py",
    "src/gateway/app.py",
    "src/gateway/static/index.html",
    "experiments/run_benchmarks.py",
    "experiments/graphical_demo.py",
    "tests/test_lamport_and_ai.py",
    "tests/test_router_scheduling.py",
    "tests/test_security_and_consent.py",
    "evidence/pytest_results.txt",
    "evidence/benchmark_transcript.txt",
    "evidence/benchmark_results.json",
    "evidence/figures/architecture_diagram.png",
    "evidence/figures/problem_doodle_scenario.png",
    "evidence/figures/docker_and_tests_terminal.png",
    "evidence/figures/scheduling_comparison.png",
    "evidence/figures/concurrency_scaling.png",
    "evidence/screenshots/01_initial_cluster_health.png",
    "evidence/screenshots/02_invalid_login_rejected.png",
    "evidence/screenshots/03_consent_blocked.png",
    "evidence/screenshots/04_round_robin_batch.png",
    "evidence/screenshots/05_least_connections_batch.png",
    "evidence/screenshots/06_ucb1_smart_routing.png",
    "evidence/screenshots/07_worker_failover.png",
    "evidence/screenshots/08_recovery_and_consent_purge.png",
]


def main() -> None:
    missing = [rel for rel in INCLUDE_FILES if not (ROOT / rel).exists()]
    if missing:
        raise FileNotFoundError(f"Missing required submission files: {missing}")

    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in INCLUDE_FILES:
            zf.write(ROOT / rel, arcname=f"411221337_Final_Project/{rel}")

    print(f"Created {OUT_ZIP} ({OUT_ZIP.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
