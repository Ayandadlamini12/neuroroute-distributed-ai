"""Automated graphical browser demo & screenshot suite for NeuroRoute."""

from __future__ import annotations

import subprocess
import time
import uuid
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOT_DIR = ROOT / "evidence" / "screenshots"
SHOT_DIR.mkdir(parents=True, exist_ok=True)
DASHBOARD_URL = "http://127.0.0.1:8000"


def _ensure_cluster_ready() -> None:
    r = httpx.get(f"{DASHBOARD_URL}/health", timeout=3.0, trust_env=False)
    r.raise_for_status()
    httpx.post(f"{DASHBOARD_URL}/api/telemetry/probe", timeout=4.0, trust_env=False)


def run_graphical_demo(headless: bool = True) -> list[Path]:
    _ensure_cluster_ready()
    demo_user = f"demo_{uuid.uuid4().hex[:6]}"
    saved: list[Path] = []

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge", headless=headless)
        except Exception:
            browser = p.chromium.launch(channel="chrome", headless=headless)

        page = browser.new_page(viewport={"width": 1360, "height": 1080})
        page.goto(DASHBOARD_URL, wait_until="networkidle")
        page.click("button:has-text('Probe Health')")
        time.sleep(1.0)

        # 1. Initial cluster telemetry (all 4 workers healthy)
        p1 = SHOT_DIR / "01_initial_cluster_health.png"
        page.screenshot(path=str(p1), full_page=True)
        saved.append(p1)
        print(f"[Screenshot] {p1.name}")

        # 2. Failed login rejection (authentication gate)
        page.fill("#username", demo_user)
        page.fill("#password", "wrongpass")
        page.click("button:has-text('Login')")
        page.wait_for_function(
            "document.getElementById('authMsg').textContent.includes('Invalid username or password')"
        )
        time.sleep(0.4)
        p2 = SHOT_DIR / "02_invalid_login_rejected.png"
        page.screenshot(path=str(p2), full_page=True)
        saved.append(p2)
        print(f"[Screenshot] {p2.name}")

        # 3. Register WITHOUT consent -> verify 403 block on submit
        page.fill("#password", "demoPass123")
        page.uncheck("#consentCheck")
        page.click("button:has-text('Register')")
        page.wait_for_function(
            "document.getElementById('authStatus').textContent.includes('consent=false')"
        )
        page.click("button:has-text('Run Single Job')")
        page.wait_for_function(
            "document.getElementById('jobMsg').textContent.includes('Consent required')"
        )
        time.sleep(0.5)
        p3 = SHOT_DIR / "03_consent_blocked.png"
        page.screenshot(path=str(p3), full_page=True)
        saved.append(p3)
        print(f"[Screenshot] {p3.name}")

        # 4. Grant consent -> run 10-job batch with Round Robin
        page.click("button:has-text('Grant Consent')")
        page.wait_for_function(
            "document.getElementById('authStatus').textContent.includes('consent=true')"
        )
        page.select_option("#strategy", "round_robin")
        page.click("button:has-text('Run 10-Job Batch')")
        page.wait_for_function(
            "document.getElementById('jobMsg').textContent.includes('Batch 10/10 completed using round_robin')",
            timeout=15000,
        )
        time.sleep(0.8)
        p4 = SHOT_DIR / "04_round_robin_batch.png"
        page.screenshot(path=str(p4), full_page=True)
        saved.append(p4)
        print(f"[Screenshot] {p4.name}")

        # 5. Least Connections batch
        page.select_option("#strategy", "least_connections")
        page.click("button:has-text('Run 10-Job Batch')")
        page.wait_for_function(
            "document.getElementById('jobMsg').textContent.includes('Batch 10/10 completed using least_connections')",
            timeout=15000,
        )
        time.sleep(0.8)
        p5 = SHOT_DIR / "05_least_connections_batch.png"
        page.screenshot(path=str(p5), full_page=True)
        saved.append(p5)
        print(f"[Screenshot] {p5.name}")

        # 6. Switch to AI Smart Router (UCB1) -> run 10-job batch
        page.select_option("#strategy", "ucb1")
        page.click("button:has-text('Run 10-Job Batch')")
        page.wait_for_function(
            "document.getElementById('jobMsg').textContent.includes('Batch 10/10 completed using ucb1')",
            timeout=15000,
        )
        time.sleep(0.8)
        p6 = SHOT_DIR / "06_ucb1_smart_routing.png"
        page.screenshot(path=str(p6), full_page=True)
        saved.append(p6)
        print(f"[Screenshot] {p6.name}")

        # 7. Kill worker-1 container -> probe health -> run 10-job batch -> capture failover
        subprocess.run(["docker", "stop", "neuroroute-worker-1"], check=True, capture_output=True)
        try:
            page.click("button:has-text('Probe Health')")
            time.sleep(1.0)
            page.click("button:has-text('Run 10-Job Batch')")
            page.wait_for_function(
                "document.getElementById('jobMsg').textContent.includes('Batch 10/10 completed using ucb1')",
                timeout=15000,
            )
            time.sleep(0.8)
            p7 = SHOT_DIR / "07_worker_failover.png"
            page.screenshot(path=str(p7), full_page=True)
            saved.append(p7)
            print(f"[Screenshot] {p7.name}")
        finally:
            subprocess.run(["docker", "start", "neuroroute-worker-1"], check=True, capture_output=True)
            time.sleep(2.5)

        # 8. Probe recovery + Revoke & Purge consent -> verify personal job history cleared
        page.click("button:has-text('Probe Health')")
        time.sleep(0.8)
        page.click("button:has-text('Revoke & Purge')")
        page.wait_for_function(
            "document.getElementById('authMsg').textContent.includes('purged')"
        )
        time.sleep(0.6)
        p8 = SHOT_DIR / "08_recovery_and_consent_purge.png"
        page.screenshot(path=str(p8), full_page=True)
        saved.append(p8)
        print(f"[Screenshot] {p8.name}")

        browser.close()

    return saved


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run NeuroRoute automated graphical demo")
    parser.add_argument("--visible", action="store_true", help="Show live browser window")
    args = parser.parse_args()
    shots = run_graphical_demo(headless=not args.visible)
    print(f"Captured {len(shots)} graphical demo screenshots in {SHOT_DIR}")
