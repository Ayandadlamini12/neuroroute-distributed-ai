# NeuroRoute Demo Video Speaker Notes (<= 10 Minutes)

Open `NeuroRoute_Demo_Presentation.pptx` in PowerPoint (Presenter View) and read through the slides below—no live clicking required.

## Slide 1: Cover Page — NeuroRoute

Hello everyone, my name is Ayanda Sibusiso Dlamini, student ID 411221337, from National Dong Hwa University. This is my Distributed Systems Final Term Project presentation for NeuroRoute: an AI-Driven Smart Load Balancer and Distributed Telemetry Control Plane.

## Slide 2: Introduction to the Problem: Why Static Routing Fails

Let's start with the problem NeuroRoute solves. Look at the left side of this scenario diagram: in a real distributed AI cluster, workers do not all have the same speed—some are fast, some are slow due to CPU load, and some may crash. A traditional Round-Robin load balancer routes blindly 1-2-3-4. So it keeps sending traffic to the slow 140-millisecond worker-3, inflating tail latency, and sends requests to crashed nodes causing errors. On the right, NeuroRoute places an authenticated, consent-enforcing gateway and an AI SmartRouter in front of the cluster. Using UCB1 + EWMA, it learns which workers are fastest, avoids slow worker-3, and uses a circuit breaker to fail over automatically when a worker crashes.

## Slide 3: Project Overview & Course Alignment

Hello everyone, my name is Ayanda Sibusiso Dlamini, student ID 411221337. This is my Distributed Systems Final Term Project: NeuroRoute — an AI-driven smart load balancer and distributed telemetry control plane. In normal distributed systems, static Round-Robin routing sends traffic equally to all workers, even when some workers are much slower or overloaded. NeuroRoute solves this by putting AI directly inside the distributed router using a UCB1 Contextual Bandit combined with EWMA latency tracking, while executing AI text classification across four independent worker containers.

## Slide 4: System Architecture: 6-Container Docker Compose Cluster

Here is the system architecture. All six services run in separate Docker containers. Users interact only with the FastAPI Gateway on port 8000. Inside the gateway, every request passes through PBKDF2 authentication and an explicit consent check before reaching the SmartRouter. The SmartRouter distributes AI inference requests across four heterogeneous worker containers: worker-1 and worker-4 are fast (10 and 15 ms), worker-2 is medium (40 ms), and worker-3 is slow (140 ms). Workers also publish periodic heartbeats to Redis, and all events carry Lamport logical timestamps.

## Slide 5: Docker Compose Deployment & Automated Test Suite

This terminal capture shows the live Docker Compose environment running all six containers—gateway, redis, and workers 1 through 4—alongside our automated pytest suite. All seven unit and integration tests pass, covering causal ordering with Lamport clocks, multi-domain AI classification, UCB1 routing preference, automatic failover, password hashing, consent gating, and cross-user isolation.

## Slide 6: Live UI Demo 1: Cluster Health & Authentication Gate

Now let's walk through the live web dashboard captured by our automated Playwright demo. On the left, we see all four workers online and healthy, with the Lamport clock tracking control-plane events. On the right, look at the zoomed red callout: attempting to log in with invalid credentials is immediately rejected with HTTP 401 ('Invalid username or password') before any AI service is provided.

## Slide 7: Live UI Demo 2: Explicit User Consent Enforcement

In this step, a new user registers without checking the consent box. As shown in the zoomed yellow callout, when they try to submit an AI inference job, the gateway blocks the request with HTTP 403: 'Consent required'. Even after consent is granted, NeuroRoute protects personal data by hashing raw input payloads with SHA-256 instead of storing plaintext.

## Slide 8: Live UI Demo 3: Round-Robin vs. AI UCB1 Smart Routing

Here we compare scheduling strategies directly in the live UI using 10-job batches. On the left, look at the zoomed Round-Robin telemetry: it sends jobs blindly to every worker, including the slow 140-millisecond worker-3, pushing latencies up. On the right, look at the zoomed green UCB1 telemetry: the router learns that worker-1 and worker-4 have higher rewards and concentrates requests on them, keeping latencies consistently low.

## Slide 9: Live UI Demo 4: Container Failure & Consent Revocation

Next, we demonstrate fault tolerance and privacy. On the left, look at the zoomed red callout: we stopped neuroroute-worker-1 with docker stop, the dashboard marks worker-1 as DOWN, the circuit breaker trips, and all 10 out of 10 jobs still succeed via healthy fallback workers. On the right, look at the green callout: worker-1 is restarted and returns to HEALTHY, and clicking 'Revoke & Purge' immediately erases the user's stored job history from SQLite.

## Slide 10: Quantitative Benchmark Results (Live 6-Container Cluster)

Finally, here are the quantitative benchmark results measured against our 6-container cluster. On the left, across 40 concurrent requests per strategy, UCB1 achieved 23.91 milliseconds average latency and 31.26 milliseconds p95 latency—a 2.68x average speedup and 4.90x tail-latency reduction compared to Round-Robin's 64.06 ms average and 153.04 ms p95. On the right, scaling from 1 to 8 concurrent clients increased throughput from 2.99 to 10.44 requests per second, a 3.49x speedup. Thank you for watching!
