"""Build NeuroRoute_Demo_Presentation.pptx with embedded images and speaker notes."""

from __future__ import annotations

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
OUT_PPTX = ROOT / "NeuroRoute_Demo_Presentation.pptx"
OUT_NOTES = ROOT / "SPEAKER_NOTES.md"

BG_DARK = RGBColor(15, 23, 42)
CARD_DARK = RGBColor(30, 41, 59)
ACCENT = RGBColor(16, 185, 129)
TEXT_LIGHT = RGBColor(248, 250, 252)
TEXT_MUTED = RGBColor(148, 163, 184)


def _style_slide_bg(slide) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG_DARK


def _add_title_and_subtitle(slide, title: str, subtitle: str = "") -> None:
    tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.3), Inches(12.1), Inches(0.95))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = ACCENT
    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.font.size = Pt(14)
        p2.font.color.rgb = TEXT_MUTED


def _add_bullets(slide, items: list[str], left=0.6, top=1.4, width=12.1, height=5.5, font_size=18) -> None:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = f"•  {item}"
        p.font.size = Pt(font_size)
        p.font.color.rgb = TEXT_LIGHT
        p.space_after = Pt(10)


def _add_image_fit(slide, img_path: Path, left: float, top: float, max_w: float, max_h: float) -> None:
    from PIL import Image

    with Image.open(img_path) as im:
        w_px, h_px = im.size
    aspect = w_px / h_px
    w = max_w
    h = w / aspect
    if h > max_h:
        h = max_h
        w = h * aspect
    x = left + (max_w - w) / 2
    y = top + (max_h - h) / 2
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def _set_notes(slide, notes_text: str) -> None:
    slide.notes_slide.notes_text_frame.text = notes_text.strip()


def main() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    slides_spec = [
        {
            "title": "NeuroRoute: AI-Driven Smart Load Balancer & Telemetry Control Plane",
            "subtitle": "Distributed Systems Final Term Project | Ayanda Sibusiso Dlamini (411221337) | NDHU",
            "bullets": [
                "Problem: Static Round-Robin load balancers send requests blindly to slow or failing nodes.",
                "Solution: A 6-container Docker Compose cluster with an online UCB1 Contextual Bandit + EWMA router.",
                "AI Workload: Multi-domain scikit-learn TF-IDF + Logistic Regression text classification.",
                "Course Alignment: Lamport Clocks, Circuit-Breaker Failover, PBKDF2 Auth, Explicit Consent & Privacy.",
            ],
            "notes": (
                "Hello everyone, my name is Ayanda Sibusiso Dlamini, student ID 411221337. "
                "This is my Distributed Systems Final Term Project: NeuroRoute — an AI-driven smart load balancer "
                "and distributed telemetry control plane. "
                "In normal distributed systems, static Round-Robin routing sends traffic equally to all workers, even "
                "when some workers are much slower or overloaded. NeuroRoute solves this by putting AI directly inside "
                "the distributed router using a UCB1 Contextual Bandit combined with EWMA latency tracking, while "
                "executing AI text classification across four independent worker containers."
            ),
        },
        {
            "title": "System Architecture: 6-Container Docker Compose Cluster",
            "subtitle": "Independent networked entities communicating over Docker bridge networking",
            "image": ROOT / "evidence" / "figures" / "architecture_diagram.png",
            "caption": "Auth/Consent Gateway + SmartRouter, Redis Telemetry Store, and 4 Heterogeneous Workers (10ms, 40ms, 140ms, 15ms).",
            "notes": (
                "Here is the system architecture. All six services run in separate Docker containers. "
                "Users interact only with the FastAPI Gateway on port 8000. Inside the gateway, every request passes "
                "through PBKDF2 authentication and an explicit consent check before reaching the SmartRouter. "
                "The SmartRouter distributes AI inference requests across four heterogeneous worker containers: "
                "worker-1 and worker-4 are fast (10 and 15 ms), worker-2 is medium (40 ms), and worker-3 is slow (140 ms). "
                "Workers also publish periodic heartbeats to Redis, and all events carry Lamport logical timestamps."
            ),
        },
        {
            "title": "Docker Compose Deployment & Automated Test Suite",
            "subtitle": "Live 6-container cluster status and 7/7 passing pytest verification",
            "image": ROOT / "evidence" / "figures" / "docker_and_tests_terminal.png",
            "caption": "docker compose ps confirms all 6 containers running; pytest verifies Lamport clocks, AI, UCB1, failover, and privacy.",
            "notes": (
                "This terminal capture shows the live Docker Compose environment running all six containers—gateway, "
                "redis, and workers 1 through 4—alongside our automated pytest suite. All seven unit and integration "
                "tests pass, covering causal ordering with Lamport clocks, multi-domain AI classification, UCB1 routing "
                "preference, automatic failover, password hashing, consent gating, and cross-user isolation."
            ),
        },
        {
            "title": "Live UI Demo 1: Cluster Health & Authentication Gate",
            "subtitle": "All 4 workers healthy on startup; invalid credentials rejected with HTTP 401",
            "images": [
                ROOT / "evidence" / "screenshots" / "01_initial_cluster_health.png",
                ROOT / "evidence" / "screenshots" / "02_invalid_login_rejected.png",
            ],
            "notes": (
                "Now let's walk through the live web dashboard captured by our automated Playwright demo. "
                "On the left, we see all four workers online and healthy, with the Lamport clock tracking control-plane events. "
                "On the right, we test identity verification required by the project guide: attempting to log in with "
                "invalid credentials is immediately rejected with HTTP 401 before any AI service is provided."
            ),
        },
        {
            "title": "Live UI Demo 2: Explicit User Consent Enforcement",
            "subtitle": "Users who decline consent (consent=false) are blocked with HTTP 403",
            "image": ROOT / "evidence" / "screenshots" / "03_consent_blocked.png",
            "caption": "Data minimization: raw input text is never stored; only SHA-256 digests are persisted after consent.",
            "notes": (
                "In this step, a new user registers without checking the consent box. "
                "When they try to submit an AI inference job, the gateway blocks the request with HTTP 403: "
                "'Consent required'. Even after consent is granted, NeuroRoute protects personal data by hashing "
                "raw input payloads with SHA-256 instead of storing plaintext."
            ),
        },
        {
            "title": "Live UI Demo 3: Round-Robin vs. Least-Connections vs. AI UCB1",
            "subtitle": "Watching the SmartRouter learn to avoid slow worker-3 in real time",
            "images": [
                ROOT / "evidence" / "screenshots" / "04_round_robin_batch.png",
                ROOT / "evidence" / "screenshots" / "06_ucb1_smart_routing.png",
            ],
            "notes": (
                "Here we compare scheduling strategies directly in the live UI using 10-job batches. "
                "On the left, Round-Robin sends jobs blindly to every worker, including the slow 140-millisecond worker-3, "
                "which pushes job latency over 150 milliseconds. "
                "On the right, after switching to AI UCB1 Bandit + EWMA, look at the UCB Pulls and Avg Reward columns: "
                "the router learns that worker-1 and worker-4 have much higher rewards and routes the batch to them, "
                "keeping job latencies around 15 to 25 milliseconds."
            ),
        },
        {
            "title": "Live UI Demo 4: Container Failure & Consent Revocation",
            "subtitle": "10/10 jobs complete when worker-1 is stopped; Revoke & Purge erases user history",
            "images": [
                ROOT / "evidence" / "screenshots" / "07_worker_failover.png",
                ROOT / "evidence" / "screenshots" / "08_recovery_and_consent_purge.png",
            ],
            "notes": (
                "Next, we demonstrate fault tolerance and privacy. On the left, we stopped the neuroroute-worker-1 "
                "container using docker stop. The dashboard marks worker-1 as DOWN in red, the circuit breaker trips, "
                "and all 10 out of 10 jobs in the batch still succeed via healthy fallback workers. "
                "On the right, worker-1 is restarted and returns to HEALTHY, and clicking 'Revoke & Purge' immediately "
                "erases the user's stored job history from SQLite."
            ),
        },
        {
            "title": "Quantitative Benchmark Results (Live 6-Container Cluster)",
            "subtitle": "2.68x lower avg latency, 4.90x lower p95 tail latency, and 3.49x concurrency scaling",
            "images": [
                ROOT / "evidence" / "figures" / "scheduling_comparison.png",
                ROOT / "evidence" / "figures" / "concurrency_scaling.png",
            ],
            "notes": (
                "Finally, here are the quantitative benchmark results measured against our 6-container cluster. "
                "On the left, across 40 concurrent requests per strategy, UCB1 achieved 23.91 milliseconds average latency "
                "and 31.26 milliseconds p95 latency—a 2.68x average speedup and 4.90x tail-latency reduction compared "
                "to Round-Robin's 64.06 ms average and 153.04 ms p95. "
                "On the right, scaling from 1 to 8 concurrent clients increased throughput from 2.99 to 10.44 requests per second, "
                "a 3.49x speedup. Thank you for watching!"
            ),
        },
    ]

    notes_md_lines = [
        "# NeuroRoute Demo Video Speaker Notes (<= 10 Minutes)\n",
        "Open `NeuroRoute_Demo_Presentation.pptx` in PowerShell / PowerPoint (Presenter View) and read through the slides below—no live clicking required.\n",
    ]

    for idx, spec in enumerate(slides_spec, start=1):
        slide = prs.slides.add_slide(blank)
        _style_slide_bg(slide)
        _add_title_and_subtitle(slide, spec["title"], spec.get("subtitle", ""))

        if "bullets" in spec:
            _add_bullets(slide, spec["bullets"], top=1.6, font_size=20)
        elif "image" in spec:
            _add_image_fit(slide, spec["image"], 0.6, 1.35, 12.1, 5.25)
            if "caption" in spec:
                tb = slide.shapes.add_textbox(Inches(0.6), Inches(6.75), Inches(12.1), Inches(0.45))
                p = tb.text_frame.paragraphs[0]
                p.text = spec["caption"]
                p.alignment = PP_ALIGN.CENTER
                p.font.size = Pt(13)
                p.font.color.rgb = TEXT_MUTED
        elif "images" in spec:
            imgs = spec["images"]
            _add_image_fit(slide, imgs[0], 0.5, 1.4, 5.95, 5.4)
            _add_image_fit(slide, imgs[1], 6.85, 1.4, 5.95, 5.4)

        _set_notes(slide, spec["notes"])
        notes_md_lines.append(f"## Slide {idx}: {spec['title']}\n\n{spec['notes']}\n")

    prs.save(str(OUT_PPTX))
    OUT_NOTES.write_text("\n".join(notes_md_lines), encoding="utf-8")
    print(f"Created {OUT_PPTX} ({OUT_PPTX.stat().st_size} bytes)")
    print(f"Created {OUT_NOTES}")


if __name__ == "__main__":
    main()
