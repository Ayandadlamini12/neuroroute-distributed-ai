# NeuroRoute — AI-Driven Smart Load Balancer & Distributed Telemetry Control Plane

**Course:** Distributed Systems (`CSIE52400 / CSIEM0140`)  
**Student:** Ayanda Sibusiso Dlamini (`411221337`)

NeuroRoute is a containerized, multi-node distributed AI inference and smart-scheduling platform. Instead of relying on static Round-Robin routing, NeuroRoute's Layer-7 **SmartRouter** learns worker performance online using a **UCB1 Contextual Bandit + EWMA Latency Predictor**, coordinates distributed events with **Lamport Logical Clocks**, recovers automatically from container failures via a **Circuit Breaker**, and enforces **PBKDF2 authentication, explicit user consent, and per-user data isolation**.

## Quick Start (Docker Compose)

1. Open `Final Project` in VS Code (or PowerShell).
2. Start the 6-container cluster (`redis`, `worker-1..4`, `gateway`):
   ```powershell
   docker compose up --build -d
   ```
3. Open the live dashboard in your browser at **http://127.0.0.1:8000**.
4. Run automated tests and live benchmarks:
   ```powershell
   python -m pytest -v
   python experiments/run_benchmarks.py
   ```
5. Stop the cluster when done:
   ```powershell
   docker compose down
   ```

## Project Layout

| Path | Purpose |
| --- | --- |
| `src/common/lamport.py` | Thread-safe Lamport logical clock (`tick`, `send_event`, `receive_event`) |
| `src/common/security.py` | PBKDF2-HMAC-SHA256 hashing, HMAC bearer tokens, consent ledger, SHA-256 payload minimization |
| `src/common/ai_engine.py` | CPU-friendly `scikit-learn` TF-IDF + LogisticRegression text classifier |
| `src/worker/app.py` | Containerized AI worker node with `/infer`, `/health`, and Redis heartbeat thread |
| `src/router/scheduler.py` | `SmartRouter` implementing `round_robin`, `least_connections`, `ucb1`, and circuit-breaker failover |
| `src/gateway/app.py` | FastAPI Auth/Consent Gateway & telemetry API |
| `src/gateway/static/index.html` | Real-time Control Plane Web Dashboard |
| `docker-compose.yml` | 6-container heterogeneous cluster (`redis`, `worker-1..4`, `gateway`) |
| `experiments/run_benchmarks.py` | Reproducible scheduling, concurrency, failover, and security/consent experiments |
| `tests/` | Automated `pytest` suite |
| `411221337_Final_Report.pdf` | Final technical & experimental report |
| `DEMO_GUIDE.md` | Step-by-step script for recording the <= 10 minute demo video |
