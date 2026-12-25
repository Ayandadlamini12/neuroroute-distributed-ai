# NeuroRoute Demo Video Speaker Notes (<= 10 Minutes)

Open `NeuroRoute_Demo_Presentation.pptx` in PowerShell / PowerPoint (Presenter View) and read through the slides below—no live clicking required.

## Slide 1: NeuroRoute: AI-Driven Smart Load Balancer & Telemetry Control Plane

Hello everyone, my name is Ayanda Sibusiso Dlamini, student ID 411221337. This is my Distributed Systems Final Term Project: NeuroRoute — an AI-driven smart load balancer and distributed telemetry control plane. In normal distributed systems, static Round-Robin routing sends traffic equally to all workers, even when some workers are much slower or overloaded. NeuroRoute solves this by putting AI directly inside the distributed router using a UCB1 Contextual Bandit combined with EWMA latency tracking, while executing AI text classification across four independent worker containers.

## Slide 2: System Architecture: 6-Container Docker Compose Cluster

Here is the system architecture. All six services run in separate Docker containers. Users interact only with the FastAPI Gateway on port 8000. Inside the gateway, every request passes through PBKDF2 authentication and an explicit consent check before reaching the SmartRouter. The SmartRouter distributes AI inference requests across four heterogeneous worker containers: worker-1 and worker-4 are fast (10 and 15 ms), worker-2 is medium (40 ms), and worker-3 is slow (140 ms). Workers also publish periodic heartbeats to Redis, and all events carry Lamport logical timestamps.

## Slide 3: Docker Compose Deployment & Automated Test Suite

This terminal capture shows the live Docker Compose environment running all six containers—gateway, redis, and workers 1 through 4—alongside our automated pytest suite. All seven unit and integration tests pass, covering causal ordering with Lamport clocks, multi-domain AI classification, UCB1 routing preference, automatic failover, password hashing, consent gating, and cross-user isolation.

## Slide 4: Live UI Demo 1: Cluster Health & Authentication Gate

Now let's walk through the live web dashboard captured by our automated Playwright demo. On the left, we see all four workers online and healthy, with the Lamport clock tracking control-plane events. On the right, we test identity verification required by the project guide: attempting to log in with invalid credentials is immediately rejected with HTTP 401 before any AI service is provided.

## Slide 5: Live UI Demo 2: Explicit User Consent Enforcement

In this step, a new user registers without checking the consent box. When they try to submit an AI inference job, the gateway blocks the request with HTTP 403: 'Consent required'. Even after consent is granted, NeuroRoute protects personal data by hashing raw input payloads with SHA-256 instead of storing plaintext.

## Slide 6: Live UI Demo 3: Round-Robin vs. Least-Connections vs. AI UCB1

Here we compare scheduling strategies directly in the live UI using 10-job batches. On the left, Round-Robin sends jobs blindly to every worker, including the slow 140-millisecond worker-3, which pushes job latency over 150 milliseconds. On the right, after switching to AI UCB1 Bandit + EWMA, look at the UCB Pulls and Avg Reward columns: the router learns that worker-1 and worker-4 have much higher rewards and routes the batch to them, keeping job latencies around 15 to 25 milliseconds.

## Slide 7: Live UI Demo 4: Container Failure & Consent Revocation

Next, we demonstrate fault tolerance and privacy. On the left, we stopped the neuroroute-worker-1 container using docker stop. The dashboard marks worker-1 as DOWN in red, the circuit breaker trips, and all 10 out of 10 jobs in the batch still succeed via healthy fallback workers. On the right, worker-1 is restarted and returns to HEALTHY, and clicking 'Revoke & Purge' immediately erases the user's stored job history from SQLite.

## Slide 8: Quantitative Benchmark Results (Live 6-Container Cluster)

Finally, here are the quantitative benchmark results measured against our 6-container cluster. On the left, across 40 concurrent requests per strategy, UCB1 achieved 23.91 milliseconds average latency and 31.26 milliseconds p95 latency—a 2.68x average speedup and 4.90x tail-latency reduction compared to Round-Robin's 64.06 ms average and 153.04 ms p95. On the right, scaling from 1 to 8 concurrent clients increased throughput from 2.99 to 10.44 requests per second, a 3.49x speedup. Thank you for watching!
