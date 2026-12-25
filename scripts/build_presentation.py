"""Build NeuroRoute_Demo_Presentation.pptx with zoom-in crops, highlight callouts, and speaker notes."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
OUT_PPTX = ROOT / "NeuroRoute_Demo_Presentation_v2.pptx"
OUT_NOTES = ROOT / "SPEAKER_NOTES.md"
ANN_DIR = ROOT / "evidence" / "annotated"
ANN_DIR.mkdir(parents=True, exist_ok=True)

BG_DARK = RGBColor(15, 23, 42)
ACCENT = RGBColor(16, 185, 129)
TEXT_LIGHT = RGBColor(248, 250, 252)
TEXT_MUTED = RGBColor(148, 163, 184)


def _annotate_with_zoom(
    src_path: Path,
    out_name: str,
    highlight_box: tuple[float, float, float, float],
    zoom_crop_box: tuple[float, float, float, float],
    label: str,
    box_color: tuple[int, int, int] = (239, 68, 68),
    zoom_corner: str = "bottom-right",
) -> Path:
    """Draw a highlight rectangle (normalized 0..1 coords) and paste a 1.8x zoomed inset."""
    with Image.open(src_path).convert("RGB") as im:
        w, h = im.size
        hx1, hy1, hx2, hy2 = (
            int(highlight_box[0] * w),
            int(highlight_box[1] * h),
            int(highlight_box[2] * w),
            int(highlight_box[3] * h),
        )
        zx1, zy1, zx2, zy2 = (
            int(zoom_crop_box[0] * w),
            int(zoom_crop_box[1] * h),
            int(zoom_crop_box[2] * w),
            int(zoom_crop_box[3] * h),
        )

        # Create zoomed inset before drawing on original
        crop = im.crop((zx1, zy1, zx2, zy2))
        target_w = int(w * 0.56)
        scale = target_w / max(1, crop.width)
        target_h = int(crop.height * scale)
        zoomed = crop.resize((target_w, target_h), Image.Resampling.LANCZOS)

        draw = ImageDraw.Draw(im)
        # Highlight box on main screenshot
        for offset in range(5):
            draw.rectangle([hx1 - offset, hy1 - offset, hx2 + offset, hy2 + offset], outline=box_color)

        # Border around zoomed inset
        pad = 6
        bordered = Image.new("RGB", (target_w + 2 * pad, target_h + 2 * pad + 28), color=box_color)
        bordered.paste(zoomed, (pad, pad + 28))
        bdraw = ImageDraw.Draw(bordered)
        try:
            font = ImageFont.truetype("arialbd.ttf", 18)
        except Exception:
            font = ImageFont.load_default()
        bdraw.text((10, 5), f"ZOOM: {label}", fill=(255, 255, 255), font=font)

        margin = 24
        if zoom_corner == "bottom-right":
            px, py = w - bordered.width - margin, h - bordered.height - margin
        elif zoom_corner == "top-right":
            px, py = w - bordered.width - margin, margin
        else:
            px, py = margin, h - bordered.height - margin

        im.paste(bordered, (px, py))
        # Connector line from highlight center to inset
        draw.line([(hx2, (hy1 + hy2) // 2), (px, py + bordered.height // 2)], fill=box_color, width=4)

        out_path = ANN_DIR / out_name
        im.save(out_path)
        return out_path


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
    p.font.size = Pt(25)
    p.font.bold = True
    p.font.color.rgb = ACCENT
    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.font.size = Pt(14)
        p2.font.color.rgb = TEXT_MUTED


def _add_bullets(slide, items: list[str], left=0.6, top=1.4, width=12.1, height=5.5, font_size=19) -> None:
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


def _add_cover_slide(prs: Presentation, blank_layout, notes: str) -> None:
    slide = prs.slides.add_slide(blank_layout)
    _style_slide_bg(slide)

    logo = ROOT / "assets" / "ndhu_logo.png"
    if logo.exists():
        _add_image_fit(slide, logo, 5.75, 0.45, 1.8, 1.55)

    tb = slide.shapes.add_textbox(Inches(0.8), Inches(2.15), Inches(11.7), Inches(3.2))
    tf = tb.text_frame
    tf.word_wrap = True

    p0 = tf.paragraphs[0]
    p0.text = "NATIONAL DONG HWA UNIVERSITY  |  CSIE52400 / CSIEM0140 DISTRIBUTED SYSTEMS"
    p0.alignment = PP_ALIGN.CENTER
    p0.font.size = Pt(13)
    p0.font.bold = True
    p0.font.color.rgb = TEXT_MUTED
    p0.space_after = Pt(16)

    p1 = tf.add_paragraph()
    p1.text = "NeuroRoute"
    p1.alignment = PP_ALIGN.CENTER
    p1.font.size = Pt(46)
    p1.font.bold = True
    p1.font.color.rgb = ACCENT
    p1.space_after = Pt(8)

    p2 = tf.add_paragraph()
    p2.text = "AI-Driven Smart Load Balancer & Distributed Telemetry Control Plane"
    p2.alignment = PP_ALIGN.CENTER
    p2.font.size = Pt(22)
    p2.font.color.rgb = TEXT_LIGHT
    p2.space_after = Pt(28)

    p3 = tf.add_paragraph()
    p3.text = "Ayanda Sibusiso Dlamini   |   Student ID: 411221337   |   26 December 2026"
    p3.alignment = PP_ALIGN.CENTER
    p3.font.size = Pt(16)
    p3.font.color.rgb = TEXT_MUTED

    _set_notes(slide, notes)


def main() -> None:
    shots = ROOT / "evidence" / "screenshots"

    # Generate zoomed & highlighted callout versions of the key UI screenshots
    ann_login = _annotate_with_zoom(
        shots / "02_invalid_login_rejected.png",
        "02_login_zoom.png",
        highlight_box=(0.06, 0.34, 0.49, 0.42),
        zoom_crop_box=(0.05, 0.14, 0.50, 0.43),
        label="HTTP 401 Invalid Credentials Blocked",
        box_color=(239, 68, 68),
    )
    ann_consent = _annotate_with_zoom(
        shots / "03_consent_blocked.png",
        "03_consent_zoom.png",
        highlight_box=(0.50, 0.34, 0.94, 0.42),
        zoom_crop_box=(0.50, 0.14, 0.94, 0.43),
        label="HTTP 403 Consent Required Gate",
        box_color=(245, 158, 11),
        zoom_corner="bottom-left",
    )
    ann_rr = _annotate_with_zoom(
        shots / "04_round_robin_batch.png",
        "04_rr_zoom.png",
        highlight_box=(0.06, 0.44, 0.94, 0.66),
        zoom_crop_box=(0.06, 0.43, 0.94, 0.66),
        label="Round-Robin Hits Slow worker-3 (140ms)",
        box_color=(245, 158, 11),
    )
    ann_ucb1 = _annotate_with_zoom(
        shots / "06_ucb1_smart_routing.png",
        "06_ucb1_zoom.png",
        highlight_box=(0.06, 0.44, 0.94, 0.66),
        zoom_crop_box=(0.06, 0.43, 0.94, 0.66),
        label="UCB1 Focuses on Fast worker-1 & worker-4",
        box_color=(16, 185, 129),
    )
    ann_failover = _annotate_with_zoom(
        shots / "07_worker_failover.png",
        "07_failover_zoom.png",
        highlight_box=(0.06, 0.49, 0.94, 0.56),
        zoom_crop_box=(0.06, 0.43, 0.94, 0.66),
        label="worker-1 DOWN -> 10/10 Batch Succeeds",
        box_color=(239, 68, 68),
    )
    ann_purge = _annotate_with_zoom(
        shots / "08_recovery_and_consent_purge.png",
        "08_purge_zoom.png",
        highlight_box=(0.06, 0.34, 0.49, 0.42),
        zoom_crop_box=(0.05, 0.30, 0.50, 0.43),
        label="worker-1 Recovered & History Purged",
        box_color=(16, 185, 129),
    )

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    slides_spec = [
        {
            "title": "Introduction to the Problem: Why Static Routing Fails",
            "subtitle": "Heterogeneous workers, node crashes, and privacy risks in distributed AI",
            "image": ROOT / "evidence" / "figures" / "problem_doodle_scenario.png",
            "caption": "Scenario: Static Round-Robin hits slow (140 ms) & crashed workers; NeuroRoute's UCB1 + Circuit Breaker routes around them.",
            "notes": (
                "Let's start with the problem NeuroRoute solves. Look at the left side of this scenario diagram: "
                "in a real distributed AI cluster, workers do not all have the same speed—some are fast, some are slow "
                "due to CPU load, and some may crash. A traditional Round-Robin load balancer routes blindly 1-2-3-4. "
                "So it keeps sending traffic to the slow 140-millisecond worker-3, inflating tail latency, and sends "
                "requests to crashed nodes causing errors. "
                "On the right, NeuroRoute places an authenticated, consent-enforcing gateway and an AI SmartRouter in front "
                "of the cluster. Using UCB1 + EWMA, it learns which workers are fastest, avoids slow worker-3, and uses "
                "a circuit breaker to fail over automatically when a worker crashes."
            ),
        },
        {
            "title": "Project Overview & Course Alignment",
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
            "subtitle": "All 4 workers healthy on startup; invalid credentials rejected with HTTP 401 (zoomed callout)",
            "images": [
                shots / "01_initial_cluster_health.png",
                ann_login,
            ],
            "notes": (
                "Now let's walk through the live web dashboard captured by our automated Playwright demo. "
                "On the left, we see all four workers online and healthy, with the Lamport clock tracking control-plane events. "
                "On the right, look at the zoomed red callout: attempting to log in with invalid credentials is immediately "
                "rejected with HTTP 401 ('Invalid username or password') before any AI service is provided."
            ),
        },
        {
            "title": "Live UI Demo 2: Explicit User Consent Enforcement",
            "subtitle": "Users who decline consent (consent=false) are blocked with HTTP 403 (zoomed callout)",
            "image": ann_consent,
            "caption": "Highlighted & zoomed callout: Gateway blocks inference with 'Consent required' until user opts in.",
            "notes": (
                "In this step, a new user registers without checking the consent box. "
                "As shown in the zoomed yellow callout, when they try to submit an AI inference job, the gateway blocks "
                "the request with HTTP 403: 'Consent required'. Even after consent is granted, NeuroRoute protects personal "
                "data by hashing raw input payloads with SHA-256 instead of storing plaintext."
            ),
        },
        {
            "title": "Live UI Demo 3: Round-Robin vs. AI UCB1 Smart Routing",
            "subtitle": "Zoomed telemetry highlights how UCB1 learns to favor fast nodes and avoid slow worker-3",
            "images": [ann_rr, ann_ucb1],
            "notes": (
                "Here we compare scheduling strategies directly in the live UI using 10-job batches. "
                "On the left, look at the zoomed Round-Robin telemetry: it sends jobs blindly to every worker, including "
                "the slow 140-millisecond worker-3, pushing latencies up. "
                "On the right, look at the zoomed green UCB1 telemetry: the router learns that worker-1 and worker-4 have "
                "higher rewards and concentrates requests on them, keeping latencies consistently low."
            ),
        },
        {
            "title": "Live UI Demo 4: Container Failure & Consent Revocation",
            "subtitle": "Zoomed callouts: worker-1 DOWN failover (10/10 succeed) and recovery + history purge",
            "images": [ann_failover, ann_purge],
            "notes": (
                "Next, we demonstrate fault tolerance and privacy. On the left, look at the zoomed red callout: we stopped "
                "neuroroute-worker-1 with docker stop, the dashboard marks worker-1 as DOWN, the circuit breaker trips, "
                "and all 10 out of 10 jobs still succeed via healthy fallback workers. "
                "On the right, look at the green callout: worker-1 is restarted and returns to HEALTHY, and clicking "
                "'Revoke & Purge' immediately erases the user's stored job history from SQLite."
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

    cover_notes = (
        "Hello everyone, my name is Ayanda Sibusiso Dlamini, student ID 411221337, from National Dong Hwa University. "
        "This is my Distributed Systems Final Term Project presentation for NeuroRoute: an AI-Driven Smart Load Balancer "
        "and Distributed Telemetry Control Plane."
    )
    _add_cover_slide(prs, blank, cover_notes)

    notes_md_lines = [
        "# NeuroRoute Demo Video Speaker Notes (<= 10 Minutes)\n",
        "Open `NeuroRoute_Demo_Presentation.pptx` in PowerPoint (Presenter View) and read through the slides below—no live clicking required.\n",
        f"## Slide 1: Cover Page — NeuroRoute\n\n{cover_notes}\n",
    ]

    for idx, spec in enumerate(slides_spec, start=2):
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
