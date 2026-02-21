# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Environment: ChromeOS Crostini (Critical Constraints)

This runs inside a ChromeOS Crostini Linux VM with severe limitations:
- **No `CAP_SYS_ADMIN`**: Cannot use kernel mounts — use `fuse2fs` instead
- **Docker btrfs bug**: "invalid tar header" errors with large images (n8n, ollama) — do not attempt to run these in Docker
- **Root disk**: ~12GB total, only ~1–1.5GB free — all large binaries/data live on the Omega drive

## Architecture: Hybrid Native + Docker

Due to Crostini constraints, the stack is split:

| Service | How it runs | Location |
|---------|-------------|----------|
| n8n | Native npm binary | `/mnt/omega_external/n8n/` |
| PostgreSQL | Docker (port 5432 exposed) | Docker volume `postgres_storage` |
| Qdrant | Docker (port 6333) | Docker volume `qdrant_storage` |
| Ollama | Native binary | `/mnt/omega_external/ollama-bin/ollama` |

The `docker-compose.yml` is used only for PostgreSQL and Qdrant. The `x-n8n` and `x-ollama` YAML anchors remain but their Docker services are not started — n8n and Ollama run as background processes instead.

**PostgreSQL port 5432 is exposed to the host** (modified from upstream) so native n8n can connect to it at `localhost:5432`.

## Omega Drive (External USB Drive)

All large data lives on a 115GB ext4 USB drive mounted at `/mnt/omega_external`:
- UUID: `382c2ef1-8beb-477b-b356-63e31e6f0654`
- Device: usually `/dev/sdb1`, may be `/dev/sda1` after USB reorder — verify with `lsblk`
- Mount method: `fuse2fs` (not `mount` — no kernel caps)
- **Drive disconnects after suspend/idle** — always verify it's mounted before starting Ollama or n8n

## Starting the Stack

```bash
# All-in-one startup (requires sudo):
sudo /usr/local/bin/start-ai-stack.sh

# Verify Omega drive is visible first:
lsblk | grep sd
sudo blkid /dev/sdb1  # should show UUID=382c2ef1-...
```

If the Omega drive is missing after a suspend/resume cycle, the Crostini VM USB subsystem is stuck. Fix: shut down Linux from ChromeOS Settings → Advanced → Developers → Linux, reopen terminal, replug drive, then run the startup script.

**Manual startup sequence** (if script fails):
```bash
# 1. Mount Omega
sudo fusermount -uz /mnt/omega_external 2>/dev/null
sudo fuse2fs /dev/sdb1 /mnt/omega_external -o rw,allow_other

# 2. Docker services (postgres + qdrant only)
sudo docker-compose up -d --force-recreate postgres qdrant

# 3. Ollama
OLLAMA_MODELS=/mnt/omega_external/ollama-models OLLAMA_HOST=0.0.0.0:11434 \
  nohup /mnt/omega_external/ollama-bin/ollama serve > /tmp/ollama.log 2>&1 &

# 4. n8n
N8N_USER_FOLDER=/mnt/omega_external/n8n-data \
  DB_TYPE=postgresdb DB_POSTGRESDB_HOST=localhost DB_POSTGRESDB_PORT=5432 \
  DB_POSTGRESDB_DATABASE=n8n DB_POSTGRESDB_USER=root DB_POSTGRESDB_PASSWORD=password \
  N8N_ENCRYPTION_KEY=super-secret-key N8N_USER_MANAGEMENT_JWT_SECRET=even-more-secret \
  N8N_PORT=5678 N8N_HOST=0.0.0.0 N8N_DIAGNOSTICS_ENABLED=false \
  nohup /mnt/omega_external/n8n/node_modules/.bin/n8n start > /tmp/n8n.log 2>&1 &
```

## Service URLs

- n8n editor: http://localhost:5678
- Ollama API: http://localhost:11434
- Qdrant: http://localhost:6333 (dashboard at `/dashboard`)

## Known Issues

### Ollama Inference Crash (exit status 2)
Ollama v0.16.2 binary uses AVX2/AVX-512 SIMD instructions not exposed by the Crostini virtual CPU. The model loads successfully but crashes at inference. Options:
- **Try older binary**: v0.3.14 had more conservative CPU dispatch
  ```bash
  curl -L https://github.com/ollama/ollama/releases/download/v0.3.14/ollama-linux-amd64 \
    -o /mnt/omega_external/ollama-bin/ollama-v0.3.14
  chmod +x /mnt/omega_external/ollama-bin/ollama-v0.3.14
  ```
- **Check CPU flags**: `grep flags /proc/cpuinfo | tr ' ' '\n' | grep -E "avx|sse" | sort -u`
- **Skip local LLM**: n8n has a built-in Anthropic node — configure with API key and bypass Ollama entirely

## Chatbot Script

`chatbot.py` — a standalone Claude API chatbot using streaming + extended thinking (`adaptive` mode). Requires `ANTHROPIC_API_KEY` env var. Uses `claude-opus-4-6` with up to 8096 output tokens.

```bash
python3 chatbot.py
```

## Key File Locations

| Item | Path |
|------|------|
| Startup script | `/usr/local/bin/start-ai-stack.sh` |
| Mount script | `/usr/local/bin/mount-omega.sh` |
| n8n binary | `/mnt/omega_external/n8n/node_modules/.bin/n8n` |
| n8n data | `/mnt/omega_external/n8n-data/` |
| Ollama binary | `/mnt/omega_external/ollama-bin/ollama` |
| Ollama models | `/mnt/omega_external/ollama-models/` |
| Logs | `/tmp/ollama.log`, `/tmp/n8n.log` |
| docker-compose | `./docker-compose.yml` |
| Credentials | `./.env` |

## Credentials (.env)

```
POSTGRES_USER=root / POSTGRES_PASSWORD=password / POSTGRES_DB=n8n
N8N_ENCRYPTION_KEY=super-secret-key
N8N_USER_MANAGEMENT_JWT_SECRET=even-more-secret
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
