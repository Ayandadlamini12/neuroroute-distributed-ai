# NeuroRoute Demo Video Guide (<= 10 Minutes)

1. **0:00 – 1:30 | Goal & Architecture (`docker compose ps`)**
   - Show `docker compose ps` in PowerShell confirming all 6 containers (`gateway`, `redis`, `worker-1..4`) are running.
   - Briefly explain the goal: AI-driven smart scheduling (`UCB1` + `EWMA`), fault-tolerant failover, Lamport clocks, and privacy/consent enforcement.
2. **1:30 – 3:30 | Authentication, Consent & Privacy (`http://127.0.0.1:8000`)**
   - Register a user **without** checking consent -> try submitting a job -> show the `403 Consent required` block.
   - Click **Grant Consent** -> submit a job -> show the result, worker ID, latency, and Lamport timestamp.
   - Click **Revoke & Purge** -> show that personal job history is immediately purged.
3. **3:30 – 6:30 | Smart Scheduling: Round-Robin vs. AI UCB1 Bandit**
   - Grant consent again, select **Round Robin**, and click **Run 10-Job Batch** -> show that slow `worker-3` (140 ms) still receives traffic and raises latency.
   - Switch to **AI Smart Router (UCB1 Bandit + EWMA)** and click **Run 10-Job Batch** -> show UCB1 concentrating requests on fast `worker-1` and `worker-4` with much lower latency.
4. **6:30 – 8:30 | Live Worker Failure & Automatic Failover**
   - In PowerShell, run `docker stop neuroroute-worker-1`.
   - Click **Run 10-Job Batch** in the dashboard -> show `worker-1` marked `DOWN`, `Failovers` incrementing, and all 10/10 jobs succeeding via `worker-4`.
   - Restart with `docker start neuroroute-worker-1`.
5. **8:30 – 10:00 | Automated Tests & Benchmark Results**
   - Show `python -m pytest -v` (7 passed) and the generated plots in `evidence/figures/`.
