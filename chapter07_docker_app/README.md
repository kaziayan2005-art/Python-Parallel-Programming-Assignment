# Chapter 7 — Containerized Python Application (System Info & Health API)

## Original Concept
In the Packt repository (`Chapter07/codes/how to containerize a Python application/`):
- `dockerize.py` — a minimal Flask `"Hello World!"` app bound to `0.0.0.0:5000` with `debug=True`.
- `Dockerfile` — builds on `python:alpine3.7` and runs as `root`.
- `requirements.txt` — lists `flask`.

## Modifications & Features
- **Zero-dependency HTTP service ([`app.py`](app.py))**: Built on Python 3.11's `http.server.ThreadingHTTPServer` instead of Flask (no third-party packages required, lighter image, thread-safe concurrent requests).
- **Practical endpoints**:
  - `GET /` — Clean HTML status dashboard with host/runtime metadata and links.
  - `GET /health` — JSON health check endpoint for container orchestration probes.
  - `GET /system` — JSON host/runtime info (hostname, PID, Python version, OS, CPU count, container detection, uptime, UTC timestamp).
  - `GET /compute?n=50000` — Lightweight prime-counting endpoint (input-validated, `2 <= n <= 200000`) returning elapsed time, hostname, and PID.
- **Modern [`Dockerfile`](Dockerfile)**:
  - Uses `python:3.11-slim` instead of end-of-life `python:alpine3.7`.
  - Sets `PYTHONDONTWRITEBYTECODE=1` and `PYTHONUNBUFFERED=1`.
  - Reads `HOST` and `PORT` from environment variables.
  - Creates and switches to a non-root user (`appuser`).
  - Defines a built-in Python `HEALTHCHECK` against `/health`.
- **Clean [`.dockerignore`](.dockerignore)**: Excludes caches, Git metadata, docs, and local test files from the build context.
- **Automated local verifier ([`test_app.py`](test_app.py))**: Tests all routes, JSON payloads, validation errors (`400`), and missing routes (`404`).

## Files
- [`app.py`](app.py) — Threaded HTTP API server.
- [`Dockerfile`](Dockerfile) — Production-style container build definition.
- [`.dockerignore`](.dockerignore) — Build context exclusions.
- [`requirements.txt`](requirements.txt) — Notes stdlib-only setup.
- [`test_app.py`](test_app.py) — Local endpoint verification suite.

## How to Run Locally (Windows 11)
Start the server:
```powershell
python chapter07_docker_app\app.py
```
Then open `http://127.0.0.1:5000` in your browser.

Run automated endpoint tests:
```powershell
python chapter07_docker_app\test_app.py
```

## How to Build & Run with Docker
> **Environment Note (Docker Verification Limitation):** Docker Desktop and WSL2 are **not installed** on the test machine, so `docker build`, `docker run`, container `HEALTHCHECK`, and Linux non-root (`appuser`) execution could **not** be executed locally. All HTTP endpoints were verified directly with `test_app.py`.
>
> Prerequisite check on the test machine (no software was installed):
> - **OS:** Windows 11 Pro (build 26300, 64-bit) — compatible with Docker Desktop.
> - **Virtualization:** Hypervisor active (`Virtualization-based security: Running`).
> - **Disk:** `157.81 GB` free on `C:` — sufficient.
> - **RAM:** `7.81 GB` total (`~0.65–0.85 GB` free under normal load) — Docker Desktop + WSL2 is tight on 8 GB RAM and would benefit from closing heavy apps and setting a `.wslconfig` memory limit (e.g., `memory=2GB`).
> - **Missing prerequisites:** `wsl` reports *Windows Subsystem for Linux is not installed*, and neither `docker` nor `podman` is installed. Installing WSL2 and Docker Desktop requires Administrator privileges and a reboot.
> - **Coexistence note:** VMware Workstation appears on `PATH`; enabling WSL2/Hyper-V alongside older VMware versions can affect VM performance.

Once Docker Desktop is installed:
```powershell
cd chapter07_docker_app
docker build -t system-info-api:1.0 .
docker run --rm -p 5000:5000 --name system-info-api system-info-api:1.0
```

Verify the container health and endpoints:
```powershell
curl http://localhost:5000/health
curl http://localhost:5000/system
curl "http://localhost:5000/compute?n=50000"
```

## Sample Test Output (`test_app.py`, Python 3.11.9, Windows 11)
```text
Testing Chapter 7 API at http://127.0.0.1:50502 ...

  [PASS] GET /                -> HTTP 200 (HTML dashboard)
  [PASS] GET /health          -> HTTP 200 {"status": "healthy", "pid": 1924, "uptime_seconds": 0.14}
  [PASS] GET /system          -> HTTP 200 (host=<hostname>, py=3.11.9, cpus=8)
  [PASS] GET /compute?n=10000 -> HTTP 200 {"n": 10000, "primes_found": 1229, "elapsed_ms": 3.04, "hostname": "<hostname>", "pid": 1924}
  [PASS] GET /compute?n=abc   -> HTTP 400 (validation error)
  [PASS] GET /missing         -> HTTP 404 (not found)

All 6 endpoint checks PASSED.
```
