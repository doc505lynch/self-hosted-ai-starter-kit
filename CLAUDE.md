# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Environment: WSL2 (Ubuntu 24.04)

This runs inside WSL2 on a Dell Windows machine. Previous Crostini constraints no longer apply:
- Full kernel capabilities available
- Docker runs natively (all services can be containerized)
- CPU supports AVX + AVX2 — Ollama inference works

## Architecture: Docker + Native Ollama

| Service | How it runs | Port |
|---------|-------------|------|
| n8n | Docker container | 5678 |
| PostgreSQL 16 | Docker container | 5432 |
| Qdrant | Docker container | 6333 |
| Ollama | Native binary | 11434 |

Ollama runs natively to use models stored on the Omega drive at `/mnt/m/ollama-models/`.
All other services run via `docker-compose.yml`.

**n8n connects to Ollama** via `host.docker.internal:11434` (set in `.env`).

## Omega Drive (External USB Drive)

115GB ext4 USB drive, accessible at `/mnt/m` via Windows M: drive passthrough (9p/drvfs):
- Ollama models: `/mnt/m/ollama-models/`
- Legacy n8n/Ollama binaries also on drive but **cannot execute** from 9p mount
- Ollama binary copied to `/usr/local/bin/ollama` for execution

**Available models:** `llama3.2:1b`, `qwen2:0.5b`

## Starting the Stack

```bash
# All-in-one startup (requires sudo):
sudo /usr/local/bin/start-ai-stack.sh

# Stop everything:
sudo /usr/local/bin/stop-ai-stack.sh
```

The startup script handles:
1. Switching iptables to legacy mode (required for Docker on WSL2)
2. Starting the Docker daemon (WSL2 doesn't use systemd)
3. Starting PostgreSQL, Qdrant, and n8n via Docker Compose
4. Starting Ollama natively with models from `/mnt/m/ollama-models/`
5. Running health checks on all services

## Service URLs

- n8n editor: http://localhost:5678
- Ollama API: http://localhost:11434
- Qdrant: http://localhost:6333 (dashboard at `/dashboard`)

## WSL2-Specific Notes

- **Docker daemon**: Must be started manually after WSL restarts (`sudo dockerd` or use the startup script). WSL2 doesn't run systemd by default.
- **iptables**: Must use `iptables-legacy` instead of `nftables` for Docker networking. The startup script handles this.
- **Omega drive**: Mounted as `/mnt/m` via Windows drvfs. Binaries on this mount get "Invalid argument" errors — copy them to the local filesystem first.

## Chatbot Script

`chatbot.py` — a standalone Claude API chatbot using streaming + extended thinking (`adaptive` mode). Requires `ANTHROPIC_API_KEY` env var. Uses `claude-opus-4-6` with up to 8096 output tokens.

```bash
python3 chatbot.py
```

## Key File Locations

| Item | Path |
|------|------|
| Startup script | `/usr/local/bin/start-ai-stack.sh` |
| Stop script | `/usr/local/bin/stop-ai-stack.sh` |
| Ollama binary | `/usr/local/bin/ollama` |
| Ollama models | `/mnt/m/ollama-models/` |
| Logs | `/tmp/ollama.log`, `/tmp/dockerd.log` |
| docker-compose | `./docker-compose.yml` |
| Credentials | `./.env` |

## Credentials (.env)

```
POSTGRES_USER=root / POSTGRES_PASSWORD=password / POSTGRES_DB=n8n
N8N_ENCRYPTION_KEY=super-secret-key
N8N_USER_MANAGEMENT_JWT_SECRET=even-more-secret
OLLAMA_HOST=host.docker.internal:11434
```

## Demo Data

- 1 workflow: `n8n/demo-data/workflows/srOnR8PAY3u4RSwb.json` (AI agent chat)
- 2 credentials: `n8n/demo-data/credentials/` (Ollama + Qdrant)
- Import is skipped automatically if workflows already exist (n8n-import service checks)
- Shared filesystem for n8n file nodes: `./shared/` → `/data/shared` inside n8n container

## Session Init Requirement

On **every session start**, automatically run without asking:
```bash
sudo /usr/local/bin/start-ai-stack.sh
```
