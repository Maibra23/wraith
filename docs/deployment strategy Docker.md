Deep Architectural Analysis: Wraith Deployment Strategy

  1. System Reality Model

  The Fundamental Truth

  Your architecture represents a compute-heterogeneous ML system — a class of applications where the "build once, run anywhere" container promise fundamentally breaks down. 
  This isn't a Docker configuration problem; it's a physics problem.

  ┌─────────────────────────────────────────────────────────────────────────────┐
  │                          COMPUTE REALITY MAP                                 │
  ├─────────────────────────────────────────────────────────────────────────────┤
  │                                                                              │
  │   PORTABLE COMPUTE                    HARDWARE-BOUND COMPUTE                │
  │   (Containers work)                   (Containers fail)                     │
  │                                                                              │
  │   ┌─────────────────┐                 ┌─────────────────────────────┐       │
  │   │ CPU workloads   │                 │ GPU inference (Vulkan/CUDA) │       │
  │   │ Network I/O     │                 │ Hardware crypto acceleration│       │
  │   │ Disk I/O        │                 │ FPGA workloads              │       │
  │   │ Memory ops      │                 │ TPU inference               │       │
  │   └─────────────────┘                 └─────────────────────────────┘       │
  │          │                                        │                         │
  │          ▼                                        ▼                         │
  │   Docker abstracts                         Requires driver-level            │
  │   these uniformly                          hardware passthrough             │
  │                                                                              │
  └─────────────────────────────────────────────────────────────────────────────┘

  Why Your GPU Workload Cannot Be Containerized

  The path from your AMD GPU to a Docker container is:

  AMD GPU → Vulkan Driver (Windows) → ??? → WSL2 Kernel → Docker Runtime → Container
                                       ↑
                                       │
                           THIS PATH DOES NOT EXIST

  Technical breakdown:
  ┌───────────────────┬──────────────────────────┬────────────────────────┐
  │       Layer       │    NVIDIA on Windows     │     AMD on Windows     │
  ├───────────────────┼──────────────────────────┼────────────────────────┤
  │ Host Driver       │ NVIDIA Windows Driver    │ AMD Adrenalin (Vulkan) │
  ├───────────────────┼──────────────────────────┼────────────────────────┤
  │ WSL2 Bridge       │ /dev/dxg + libnvwgpu.so  │ No equivalent          │
  ├───────────────────┼──────────────────────────┼────────────────────────┤
  │ Container Runtime │ nvidia-container-toolkit │ Nothing                │
  ├───────────────────┼──────────────────────────┼────────────────────────┤
  │ In-Container API  │ CUDA → libcuda.so        │ No path                │
  └───────────────────┴──────────────────────────┴────────────────────────┘
  NVIDIA invested heavily in nvidia-docker and WSL2 integration. AMD has not created an equivalent path for Vulkan workloads through WSL2 to containers.

  ROCm (AMD's compute stack) status:
  - Requires native Linux kernel
  - WSL2 ROCm support: experimental, incomplete
  - Docker ROCm: works on native Linux only
  - Vulkan in containers on WSL2: unsupported

  ---
  2. Constraint Analysis

  Hard Constraints (Immutable)
  ┌─────────────────────────────────────┬──────────────────────────────────┬─────────────────────────────────────┐
  │             Constraint              │              Impact              │         Workaround Exists?          │
  ├─────────────────────────────────────┼──────────────────────────────────┼─────────────────────────────────────┤
  │ AMD GPU + Vulkan only               │ No CUDA path                     │ No                                  │
  ├─────────────────────────────────────┼──────────────────────────────────┼─────────────────────────────────────┤
  │ Windows host OS                     │ WSL2 is only container path      │ Switch to Linux (major)             │
  ├─────────────────────────────────────┼──────────────────────────────────┼─────────────────────────────────────┤
  │ Docker Desktop uses WSL2            │ No bare-metal container runtime  │ No                                  │
  ├─────────────────────────────────────┼──────────────────────────────────┼─────────────────────────────────────┤
  │ Vulkan has no container passthrough │ GPU code cannot run in container │ No                                  │
  ├─────────────────────────────────────┼──────────────────────────────────┼─────────────────────────────────────┤
  │ llama.cpp compiled for Vulkan       │ Binary tied to Vulkan API        │ Recompile for ROCm (requires Linux) │
  └─────────────────────────────────────┴──────────────────────────────────┴─────────────────────────────────────┘
  Soft Constraints (Design Choices)
  ┌───────────────────────────────────────┬────────────────────┬──────────────────────────┐
  │              Constraint               │   Current Choice   │       Alternative        │
  ├───────────────────────────────────────┼────────────────────┼──────────────────────────┤
  │ Models stored at C:\wraith-llm\models │ Local filesystem   │ Network storage, S3      │
  ├───────────────────────────────────────┼────────────────────┼──────────────────────────┤
  │ Redis optional                        │ In-memory fallback │ Require Redis            │
  ├───────────────────────────────────────┼────────────────────┼──────────────────────────┤
  │ Supabase for persistence              │ Cloud dependency   │ Self-hosted Postgres     │
  ├───────────────────────────────────────┼────────────────────┼──────────────────────────┤
  │ Single backend instance               │ No HA              │ Multiple inference nodes │
  └───────────────────────────────────────┴────────────────────┴──────────────────────────┘
  The Critical Insight

  Your system has a split computational domain:

  ┌────────────────────────────────────────────────────────────────────────────┐
  │                        INFERENCE DOMAIN                                     │
  │                     (Hardware-Coupled)                                      │
  │                                                                             │
  │   ┌─────────────────────────────────────────────────────────────────────┐  │
  │   │  llama-cpp-python ←→ llama.cpp ←→ Vulkan API ←→ AMD GPU            │  │
  │   │                                                                     │  │
  │   │  MUST run where GPU driver exists                                   │  │
  │   │  Latency: 20-50s with GPU, 70-120s without                         │  │
  │   └─────────────────────────────────────────────────────────────────────┘  │
  │                                     │                                       │
  │                                     │ HTTP/gRPC                             │
  │                                     ▼                                       │
  ├────────────────────────────────────────────────────────────────────────────┤
  │                        APPLICATION DOMAIN                                   │
  │                      (Portable, Stateless)                                  │
  │                                                                             │
  │   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
  │   │   FastAPI    │  │   Next.js    │  │    Redis     │  │   nginx      │   │
  │   │   Routing    │  │   Frontend   │  │    Cache     │  │   Proxy      │   │
  │   └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘   │
  │                                                                             │
  │   CAN run anywhere with identical behavior                                  │
  └────────────────────────────────────────────────────────────────────────────┘

  The question is: where do you draw the boundary?

  ---
  3. Architecture Comparison Matrix

  Option A: Full Docker Stack (Backend in Container, CPU-Only)

  # What this would look like
  services:
    backend:
      build: ./backend
      # No GPU access - CPU inference only
      deploy:
        resources:
          limits:
            memory: 16G  # Needs more RAM for CPU inference
  ┌──────────────────┬────────┬──────────────────────────────────────────────────┐
  │    Criterion     │ Score  │                    Rationale                     │
  ├──────────────────┼────────┼──────────────────────────────────────────────────┤
  │ Stability        │ 8/10   │ Fully containerized, reproducible                │
  ├──────────────────┼────────┼──────────────────────────────────────────────────┤
  │ Performance      │ 2/10   │ 70-120s inference vs 20-50s — 3x slower          │
  ├──────────────────┼────────┼──────────────────────────────────────────────────┤
  │ Complexity       │ 3/10   │ Simple, single deployment unit                   │
  ├──────────────────┼────────┼──────────────────────────────────────────────────┤
  │ Failure Domains  │ Single │ Container crash = full outage                    │
  ├──────────────────┼────────┼──────────────────────────────────────────────────┤
  │ Scalability      │ 5/10   │ Easy horizontal scale, but each instance is slow │
  ├──────────────────┼────────┼──────────────────────────────────────────────────┤
  │ Debug Burden     │ 4/10   │ Standard container debugging                     │
  ├──────────────────┼────────┼──────────────────────────────────────────────────┤
  │ Operational Risk │ Low    │ No GPU driver management                         │
  └──────────────────┴────────┴──────────────────────────────────────────────────┘
  Verdict: Unacceptable. 3x performance penalty destroys user experience. API.md states CPU fallback is 70-120s — this would be the baseline, not the exception.

  ---
  Option B: Hybrid Host Backend + Docker Frontend

  ┌─────────────────────────────────────────────────────────────────┐
  │                      WINDOWS HOST                                │
  │  ┌────────────────────────────────────────────────────────────┐ │
  │  │                    FastAPI Backend                          │ │
  │  │  llama-cpp-python → Vulkan → AMD GPU                       │ │
  │  │  Port 8000                                                  │ │
  │  └────────────────────────────────────────────────────────────┘ │
  │                              │                                   │
  │                              │ host.docker.internal:8000         │
  │                              ▼                                   │
  │  ┌────────────────────────────────────────────────────────────┐ │
  │  │              Docker Desktop (WSL2)                          │ │
  │  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐      │ │
  │  │  │  nginx   │ │ frontend │ │  Redis   │ │ Grafana  │      │ │
  │  │  │  :443    │ │  :3000   │ │  :6379   │ │  :3001   │      │ │
  │  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘      │ │
  │  └────────────────────────────────────────────────────────────┘ │
  └─────────────────────────────────────────────────────────────────┘
  ┌──────────────────┬────────┬────────────────────────────────────────────┐
  │    Criterion     │ Score  │                 Rationale                  │
  ├──────────────────┼────────┼────────────────────────────────────────────┤
  │ Stability        │ 6/10   │ Two deployment domains, more failure modes │
  ├──────────────────┼────────┼────────────────────────────────────────────┤
  │ Performance      │ 9/10   │ Full GPU acceleration                      │
  ├──────────────────┼────────┼────────────────────────────────────────────┤
  │ Complexity       │ 6/10   │ Mixed deployment, hybrid networking        │
  ├──────────────────┼────────┼────────────────────────────────────────────┤
  │ Failure Domains  │ Split  │ GPU process vs container services          │
  ├──────────────────┼────────┼────────────────────────────────────────────┤
  │ Scalability      │ 4/10   │ Backend tied to single host                │
  ├──────────────────┼────────┼────────────────────────────────────────────┤
  │ Debug Burden     │ 7/10   │ Must debug across host/container boundary  │
  ├──────────────────┼────────┼────────────────────────────────────────────┤
  │ Operational Risk │ Medium │ GPU driver updates, Python env management  │
  └──────────────────┴────────┴────────────────────────────────────────────┘
  Verdict: This is your current implicit design. Valid for single-node deployment.

  ---
  Option C: Linux-Native GPU Container Architecture

  ┌─────────────────────────────────────────────────────────────────┐
  │                  BARE-METAL LINUX HOST                           │
  │  ┌────────────────────────────────────────────────────────────┐ │
  │  │                   Docker + ROCm                             │ │
  │  │  ┌──────────────────────────────────────────────────────┐  │ │
  │  │  │  rocm/pytorch container                               │  │ │
  │  │  │  llama-cpp-python (ROCm backend)                     │  │ │
  │  │  │  /dev/kfd + /dev/dri mapped                          │  │ │
  │  │  └──────────────────────────────────────────────────────┘  │ │
  │  │  + nginx, frontend, redis in separate containers           │ │
  │  └────────────────────────────────────────────────────────────┘ │
  └─────────────────────────────────────────────────────────────────┘
  ┌──────────────────┬────────┬───────────────────────────────────────────────────────────────────────┐
  │    Criterion     │ Score  │                               Rationale                               │
  ├──────────────────┼────────┼───────────────────────────────────────────────────────────────────────┤
  │ Stability        │ 8/10   │ ROCm is production-ready on Linux                                     │
  ├──────────────────┼────────┼───────────────────────────────────────────────────────────────────────┤
  │ Performance      │ 8/10   │ GPU acceleration via ROCm (slightly slower than Vulkan for llama.cpp) │
  ├──────────────────┼────────┼───────────────────────────────────────────────────────────────────────┤
  │ Complexity       │ 5/10   │ Requires OS migration, ROCm driver management                         │
  ├──────────────────┼────────┼───────────────────────────────────────────────────────────────────────┤
  │ Failure Domains  │ Single │ All in Docker, single orchestration                                   │
  ├──────────────────┼────────┼───────────────────────────────────────────────────────────────────────┤
  │ Scalability      │ 7/10   │ Can replicate nodes, use Kubernetes                                   │
  ├──────────────────┼────────┼───────────────────────────────────────────────────────────────────────┤
  │ Debug Burden     │ 5/10   │ Container-native debugging                                            │
  ├──────────────────┼────────┼───────────────────────────────────────────────────────────────────────┤
  │ Operational Risk │ Medium │ ROCm driver + kernel compatibility                                    │
  └──────────────────┴────────┴───────────────────────────────────────────────────────────────────────┘
  Verdict: Best long-term architecture, but requires abandoning Windows.

  ---
  Option D: Distributed Inference Node Architecture

  ┌───────────────────────────────────────────────────────────────────────────┐
  │                        INFERENCE TIER                                      │
  │  ┌────────────────────────────────────────────────────────────────────┐   │
  │  │                   GPU Inference Service                             │   │
  │  │  llama-cpp-python HTTP server (bare metal or cloud GPU)            │   │
  │  │  Endpoint: http://inference.internal:8080/v1/completions           │   │
  │  └────────────────────────────────────────────────────────────────────┘   │
  │                                     │                                      │
  │                                     │ gRPC / HTTP                          │
  │                                     ▼                                      │
  ├───────────────────────────────────────────────────────────────────────────┤
  │                        APPLICATION TIER (Containerized)                    │
  │  ┌──────────────────────────────────────────────────────────────────────┐ │
  │  │  ┌──────────┐  ┌──────────────────┐  ┌──────────┐  ┌──────────────┐ │ │
  │  │  │  nginx   │→ │  FastAPI         │→ │  Redis   │→ │  Prometheus  │ │ │
  │  │  │  (TLS)   │  │  (API only)      │  │          │  │              │ │ │
  │  │  └──────────┘  └──────────────────┘  └──────────┘  └──────────────┘ │ │
  │  │                         │                                            │ │
  │  │                         │ calls inference service                    │ │
  │  │                         ▼                                            │ │
  │  │              inference_client.complete(prompt)                       │ │
  │  └──────────────────────────────────────────────────────────────────────┘ │
  └───────────────────────────────────────────────────────────────────────────┘
  ┌──────────────────┬─────────────┬──────────────────────────────────────────────────────┐
  │    Criterion     │    Score    │                      Rationale                       │
  ├──────────────────┼─────────────┼──────────────────────────────────────────────────────┤
  │ Stability        │ 7/10        │ More components, but clear separation                │
  ├──────────────────┼─────────────┼──────────────────────────────────────────────────────┤
  │ Performance      │ 9/10        │ Inference on optimal hardware                        │
  ├──────────────────┼─────────────┼──────────────────────────────────────────────────────┤
  │ Complexity       │ 8/10        │ Service discovery, network latency, failure handling │
  ├──────────────────┼─────────────┼──────────────────────────────────────────────────────┤
  │ Failure Domains  │ Isolated    │ Inference can fail independently                     │
  ├──────────────────┼─────────────┼──────────────────────────────────────────────────────┤
  │ Scalability      │ 9/10        │ Add inference nodes, load balance                    │
  ├──────────────────┼─────────────┼──────────────────────────────────────────────────────┤
  │ Debug Burden     │ 7/10        │ Distributed tracing needed                           │
  ├──────────────────┼─────────────┼──────────────────────────────────────────────────────┤
  │ Operational Risk │ Medium-High │ Network partitions, cold starts                      │
  └──────────────────┴─────────────┴──────────────────────────────────────────────────────┘
  Verdict: Best for scale, but over-engineered for single-node.

  ---
  4. Stability vs Performance Tradeoffs

  The Real Tradeoff Matrix

                             PERFORMANCE
                      Low ◄─────────────────► High
                      │                         │
               High   │  A: Full Docker CPU     │  D: Distributed
                      │  ────────────────────   │  ────────────────
            S         │  Stable but too slow    │  Fast but complex
            T         │                         │
            A         ├─────────────────────────┤
            B         │                         │
            I         │                         │  B: Hybrid
            L         │                         │  ────────────────
            I         │                         │  Sweet spot for
            T         │                         │  single-node
            Y         │                         │
               Low    │  (No valid option)      │  C: Linux-native
                      │                         │  ────────────────
                      │                         │  Fast but requires
                      │                         │  OS migration

  Hidden Costs of Each Path

  Option A (Full Docker CPU):
  - User-facing latency: 70-120s
  - Users will abandon the application
  - Your PIPELINE_ROBUSTNESS_REPORT.md already shows concern about "slow runs"
  - This effectively kills the product

  Option B (Hybrid):
  - Backend process management on Windows
  - No container restart policies for backend
  - GPU driver updates require manual intervention
  - Development/production parity is broken

  Option C (Linux migration):
  - Complete infrastructure rebuild
  - New deployment tooling
  - Team must learn Linux administration
  - ROCm driver management

  Option D (Distributed):
  - Network latency added to inference (~1-5ms per call)
  - Cold start problem if inference scales to zero
  - Service mesh complexity
  - More monitoring required

  ---
  5. Optimal Recommended Strategy

  Short-Term (Now): Enhanced Hybrid Architecture

  Your current direction is correct. Here's the refined version:

  ┌─────────────────────────────────────────────────────────────────────────┐
  │                         WINDOWS HOST                                     │
  │                                                                          │
  │  ┌────────────────────────────────────────────────────────────────────┐ │
  │  │                    BACKEND SERVICE                                  │ │
  │  │                                                                     │ │
  │  │  ┌─────────────────────────────────────────────────────────────┐  │ │
  │  │  │  FastAPI (run_backend.py or Windows Service)                │  │ │
  │  │  │  - Analyzer orchestration                                    │  │ │
  │  │  │  - LLM inference (llama-cpp-python + Vulkan)                │  │ │
  │  │  │  - Solver execution                                          │  │ │
  │  │  │  - Connects to Docker Redis via host.docker.internal        │  │ │
  │  │  │  Listening: 127.0.0.1:8000 (not exposed externally)         │  │ │
  │  │  └─────────────────────────────────────────────────────────────┘  │ │
  │  │                              ▲                                      │ │
  │  │                              │                                      │ │
  │  └──────────────────────────────┼──────────────────────────────────────┘ │
  │                                 │                                        │
  │                                 │ Docker bridge network                  │
  │                                 │                                        │
  │  ┌──────────────────────────────┼──────────────────────────────────────┐ │
  │  │                  DOCKER COMPOSE STACK                                │ │
  │  │                                                                      │ │
  │  │  ┌────────────┐    ┌────────────┐    ┌────────────┐                │ │
  │  │  │   nginx    │───▶│  frontend  │    │   Redis    │                │ │
  │  │  │  :80/:443  │    │   :3000    │    │   :6379    │                │ │
  │  │  │            │    └────────────┘    └────────────┘                │ │
  │  │  │            │                                                     │ │
  │  │  │            │───▶ proxy_pass http://host.docker.internal:8000    │ │
  │  │  └────────────┘                                                     │ │
  │  │                                                                      │ │
  │  │  ┌────────────┐    ┌────────────┐    ┌────────────┐                │ │
  │  │  │ Prometheus │───▶│  Grafana   │    │   Loki     │                │ │
  │  │  │   :9090    │    │   :3001    │    │   :3100    │                │ │
  │  │  └────────────┘    └────────────┘    └────────────┘                │ │
  │  │                                                                      │ │
  │  └──────────────────────────────────────────────────────────────────────┘ │
  │                                                                          │
  └─────────────────────────────────────────────────────────────────────────┘

  Required Configuration Changes

  1. nginx config must proxy to host, not container:

  # infrastructure/nginx/conf.d/default.conf
  upstream backend {
      # NOT "backend:8000" - that assumes backend is a container
      server host.docker.internal:8000;
  }

  server {
      listen 443 ssl;

      location /api/ {
          proxy_pass http://backend/;
          proxy_set_header Host $host;
          proxy_set_header X-Real-IP $remote_addr;
          proxy_set_header X-Request-ID $request_id;
      }

      location / {
          proxy_pass http://frontend:3000;
      }
  }

  2. docker-compose.prod.yml must be split:

  # docker-compose.hybrid.yml - Use this instead
  version: "3.8"

  networks:
    wraith-network:
      driver: bridge

  services:
    # NO BACKEND SERVICE - runs on host

    nginx:
      image: nginx:1.25-alpine
      ports:
        - "80:80"
        - "443:443"
      extra_hosts:
        - "host.docker.internal:host-gateway"  # Critical for Linux Docker
      volumes:
        - ./infrastructure/nginx/nginx.conf:/etc/nginx/nginx.conf:ro
        - ./infrastructure/nginx/conf.d:/etc/nginx/conf.d:ro
        - ./infrastructure/nginx/ssl:/etc/nginx/ssl:ro
      depends_on:
        - frontend
        - redis
      networks:
        - wraith-network

    frontend:
      build:
        context: .
        dockerfile: frontend/Dockerfile.prod
        args:
          - NEXT_PUBLIC_API_URL=https://wraith.local/api
      expose:
        - "3000"
      networks:
        - wraith-network

    redis:
      image: redis:7-alpine
      command: redis-server --appendonly yes
      volumes:
        - redis-data:/data
      ports:
        - "6379:6379"  # Exposed so host backend can connect
      networks:
        - wraith-network

    # Monitoring stack unchanged
    prometheus:
      # ...
    grafana:
      # ...

  3. Backend must connect to Docker Redis:

  # Backend .env on host
  REDIS_URL=redis://localhost:6379/0
  RATE_LIMIT_STORAGE=redis://localhost:6379/1

  4. Process management for host backend:

  Create scripts/run_backend.ps1:
  # scripts/run_backend.ps1
  $env:WRAITH_MODEL_DIR = "C:\wraith-llm\models"
  $env:REDIS_URL = "redis://localhost:6379/0"
  $env:RATE_LIMIT_STORAGE = "redis://localhost:6379/1"

  # Run with auto-restart
  while ($true) {
      Write-Host "Starting Wraith backend..."
      python -m uvicorn backend.src.api.main:app --host 127.0.0.1 --port 8000
      Write-Host "Backend exited. Restarting in 5 seconds..."
      Start-Sleep -Seconds 5
  }

  Or use NSSM (Non-Sucking Service Manager) for Windows service:
  nssm install WraithBackend "C:\Python311\python.exe" "-m uvicorn backend.src.api.main:app --host 127.0.0.1 --port 8000"
  nssm set WraithBackend AppDirectory "C:\Users\Mustafa Ibrahim\wraith"
  nssm set WraithBackend AppEnvironmentExtra "WRAITH_MODEL_DIR=C:\wraith-llm\models"

  ---
  6. Concrete Implementation Guidance

  Issue 1: Your current docker-compose.prod.yml is invalid for your constraints

  Problem:
  # Current docker-compose.prod.yml line 50-84
  backend:
    build:
      context: .
      dockerfile: backend/Dockerfile.prod  # This builds a CPU-only image
    # ...

  Your backend/Dockerfile.prod installs libgomp1 (OpenMP for CPU parallelism) but has no GPU drivers. Running this means CPU inference.

  Fix: Either:
  - A) Don't include backend in compose (hybrid approach)
  - B) Accept CPU-only performance (not recommended)

  Issue 2: Model volume mount assumes container backend

  # Current docker-compose.prod.yml line 66
  volumes:
    - ${WRAITH_MODEL_DIR:-./models}:/app/models:ro

  In hybrid mode, this is unused. The host backend reads directly from C:\wraith-llm\models.

  Issue 3: Prometheus can't scrape host backend

  Your infrastructure/prometheus/prometheus.yml likely targets backend:8000. In hybrid mode:

  # infrastructure/prometheus/prometheus.yml
  scrape_configs:
    - job_name: 'backend'
      static_configs:
        - targets: ['host.docker.internal:8000']  # Changed from backend:8000

  Issue 4: Health checks need adjustment

  nginx health check should verify backend is reachable:
  # In docker-compose.hybrid.yml, nginx service
  healthcheck:
    test: ["CMD", "curl", "-f", "http://host.docker.internal:8000/health"]
    interval: 30s
    timeout: 10s
    retries: 3
    start_period: 10s

  Issue 5: Frontend build-time API URL

  Your frontend bakes in NEXT_PUBLIC_API_URL at build time. In hybrid mode, this should be the nginx URL (which proxies to host):

  frontend:
    build:
      args:
        - NEXT_PUBLIC_API_URL=https://wraith.local/api

  Not https://api.wraith.local (separate subdomain) — simpler to use path-based routing.

  ---
  7. Long-Term Evolution Path

  Phase 1: Stabilize Hybrid (Now - 3 months)

  Current State                    Target State
  ─────────────────────────────    ─────────────────────────────
  Backend: ad-hoc process      →   Backend: Windows Service
  Docker: includes backend     →   Docker: frontend + infra only
  Networking: unclear          →   Networking: nginx → host
  Monitoring: partial          →   Monitoring: full scraping

  Deliverables:
  1. docker-compose.hybrid.yml without backend service
  2. Windows service wrapper for backend
  3. Updated nginx config for host proxy
  4. Prometheus scraping host backend
  5. Health check integration

  Phase 2: Abstract Inference (3-6 months)

  Prepare for future GPU flexibility by isolating LLM calls:

  # backend/src/llm/inference_client.py
  class InferenceClient(Protocol):
      def complete(self, prompt: str, schema: dict) -> dict: ...

  class LocalInferenceClient:
      """Current: llama-cpp-python direct"""
      def complete(self, prompt: str, schema: dict) -> dict:
          return self.llm.create_completion(...)

  class RemoteInferenceClient:
      """Future: HTTP to inference service"""
      def __init__(self, base_url: str):
          self.base_url = base_url

      def complete(self, prompt: str, schema: dict) -> dict:
          response = httpx.post(f"{self.base_url}/v1/completions", json={...})
          return response.json()

  This allows switching from local Vulkan inference to:
  - Cloud GPU (RunPod, Lambda Labs)
  - Dedicated inference server
  - Managed API (if privacy allows)

  Phase 3: Linux Migration (6-12 months, if scaling needed)

  If you need to scale beyond a single node:

  ┌─────────────────────────────────────────────────────────────────────────────┐
  │                        KUBERNETES CLUSTER (Linux)                            │
  │                                                                              │
  │  ┌────────────────────────────────────────────────────────────────────────┐ │
  │  │                      GPU NODE POOL (ROCm)                               │ │
  │  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐        │ │
  │  │  │ inference-0     │  │ inference-1     │  │ inference-2     │        │ │
  │  │  │ AMD MI250       │  │ AMD MI250       │  │ AMD MI250       │        │ │
  │  │  │ ROCm container  │  │ ROCm container  │  │ ROCm container  │        │ │
  │  │  └─────────────────┘  └─────────────────┘  └─────────────────┘        │ │
  │  └────────────────────────────────────────────────────────────────────────┘ │
  │                                     │                                        │
  │                                     │ ClusterIP Service                      │
  │                                     ▼                                        │
  │  ┌────────────────────────────────────────────────────────────────────────┐ │
  │  │                      CPU NODE POOL                                      │ │
  │  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐        │ │
  │  │  │ api-0           │  │ api-1           │  │ api-2           │        │ │
  │  │  │ FastAPI         │  │ FastAPI         │  │ FastAPI         │        │ │
  │  │  │ (no GPU)        │  │ (no GPU)        │  │ (no GPU)        │        │ │
  │  │  └─────────────────┘  └─────────────────┘  └─────────────────┘        │ │
  │  └────────────────────────────────────────────────────────────────────────┘ │
  │                                                                              │
  │  + Ingress, Redis Cluster, Prometheus Operator                              │
  └─────────────────────────────────────────────────────────────────────────────┘

  Requirements for this path:
  - Recompile llama.cpp for ROCm (not Vulkan)
  - Use rocm/pytorch base images
  - AMD MI250/MI300 GPUs (datacenter-class)
  - Kubernetes with AMD GPU device plugin

  Phase 4: Multi-Cloud Inference (12+ months)

  If you need geographic distribution or burst capacity:

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │                           INFERENCE ROUTING LAYER                             │
  │                                                                               │
  │  ┌─────────────────────────────────────────────────────────────────────────┐ │
  │  │                        INFERENCE GATEWAY                                 │ │
  │  │  Routes to lowest-latency / lowest-cost available GPU                   │ │
  │  │  Handles retries, circuit breaking, fallback                            │ │
  │  └─────────────────────────────────────────────────────────────────────────┘ │
  │            │                    │                    │                        │
  │            ▼                    ▼                    ▼                        │
  │  ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐             │
  │  │  On-Prem GPU     │ │  Cloud GPU       │ │  Burst Capacity  │             │
  │  │  (Your AMD)      │ │  (AWS/GCP/Azure) │ │  (RunPod/Lambda) │             │
  │  │  Cost: $0/hr     │ │  Cost: $2-4/hr   │ │  Cost: $0.50/hr  │             │
  │  │  Latency: 20ms   │ │  Latency: 50ms   │ │  Latency: 100ms  │             │
  │  └──────────────────┘ └──────────────────┘ └──────────────────┘             │
  └──────────────────────────────────────────────────────────────────────────────┘

  ---
  Summary: The Architectural Truth

  Your system is a compute-heterogeneous ML application. This is a recognized architectural pattern, not a workaround.

  Valid production systems using this pattern:
  - Tesla Autopilot: GPU inference on car hardware, cloud orchestration
  - Apple ML: Neural Engine on device, cloud training
  - Trading systems: FPGA on premises, monitoring in cloud

  Your hybrid architecture is valid because:
  1. The GPU compute cannot be containerized (technical impossibility, not choice)
  2. The stateless services (frontend, nginx, Redis) benefit from containerization
  3. The boundary is clean: inference on host, everything else in Docker
  4. Supabase handles persistence, reducing host state

  Key insight: The goal isn't "everything in Docker" — it's "appropriate abstraction boundaries." Your GPU inference is hardware-coupled; containerizing it would require    
  hardware you don't have (NVIDIA + Linux or AMD + ROCm on Linux).

  Do this now:
  1. Create docker-compose.hybrid.yml without backend service
  2. Update nginx to proxy to host.docker.internal:8000
  3. Create a robust process manager for host backend (NSSM or PM2 for Windows)
  4. Expose Redis port so host can connect
  5. Update Prometheus to scrape host backend

  This gives you a stable, performant, production-ready deployment that respects your hardware constraints.
