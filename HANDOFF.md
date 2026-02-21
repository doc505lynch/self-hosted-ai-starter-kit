# Session Handoff - Self-Hosted AI Starter Kit Setup

**Last Updated:** 2026-02-20
**Previous entry:** 2026-02-19 (see below for full history)

---

## Current Status (2026-02-20)

| Service | Status |
|---------|--------|
| n8n | ❌ Down — Omega drive not mounted |
| PostgreSQL | ✅ Healthy (Docker, port 5432) |
| Qdrant | ✅ Running (Docker, port 6333) |
| Ollama | ❌ Down — Omega drive not mounted |
| Omega Drive | ❌ NOT MOUNTED — see issue below |

---

## BLOCKING ISSUE: Omega Drive Not Mounting (2026-02-20)

### Root Cause
The Omega drive (Hitachi HDS72251 2VLAT20, 115GB ext4 in powered USB enclosure) is physically connected but the USB subsystem inside the Crostini VM entered an error state after a **suspend/resume cycle**.

### What Was Confirmed
- Drive IS recognized when connected fresh: appears as `/dev/sdb` with partition `/dev/sdb1`
- `fuse2fs` mount via UUID works correctly when the device is visible
- After suspend, the kernel logged `couldn't allocate usb_device` and the device disappeared
- `/dev/sdb1` is no longer present — USB subsystem stuck in error state

### Fix Required (do this first thing next session)
The Crostini VM USB subsystem must be fully reset:

1. **Shut down the Linux environment** from ChromeOS:
   - Settings → Advanced → Developers → Linux → **Shut down Linux environment**
2. **Reopen the terminal** (starts a fresh Termina VM with clean USB state)
3. **Plug in the Omega drive** after terminal opens
4. **Run the startup script:**
   ```bash
   sudo /usr/local/bin/start-ai-stack.sh
   ```

### Verify Drive Is Visible Before Running Script
```bash
lsblk | grep sd      # Should show sdb and sdb1
sudo blkid /dev/sdb1 # Should show UUID=382c2ef1-8beb-477b-b356-63e31e6f0654
```

### Manual Mount (if startup script fails)
```bash
sudo fusermount -uz /mnt/omega_external 2>/dev/null
sudo fuse2fs /dev/sdb1 /mnt/omega_external -o rw,allow_other
# Note: may be /dev/sda1 if USB order changed — use lsblk to confirm
```

---

## Session Init Requirement
**ALWAYS run on session start without asking:**
```bash
sudo /usr/local/bin/start-ai-stack.sh
```

---

## Previous Status (2026-02-19)

| Service | Status |
|---------|--------|
| n8n | ✅ Running (http://localhost:5678) |
| PostgreSQL | ✅ Healthy (Docker, port 5432 exposed) |
| Qdrant | ✅ Running (http://localhost:6333) |
| Ollama server | ✅ Running (http://localhost:11434) |
| llama3.2:1b inference | ❌ Runner crashes — exit status 2 (see below) |

---

## Ollama Inference Problem

The llama runner crashes on every inference attempt after model tensors load successfully.

**Error:**
```
"llama runner process has terminated: exit status 2"
```

**Log evidence** (`/tmp/ollama.log`):
```
load_tensors: loading model tensors, this can take a while... (mmap = false)
load_tensors:          CPU model buffer size =  1252.41 MiB
[then crash with signal + goroutine dump]
signal arrived during cgo execution
```

**Root cause hypothesis:** Ollama v0.16.2 compiled with CPU instructions (AVX2 / AVX-512) not exposed by the ChromeOS Crostini virtual CPU. The model loads fine (Go code), then crashes when llama.cpp runs inference via cgo using unsupported SIMD instructions.

Note: Earlier `signal: killed` crashes were due to the fuse2fs Omega drive disconnecting — that is now fixed. This `exit status 2` crash is a separate CPU compatibility issue.

---

## Recommended Next Steps for Inference

### Option A: Try an older Ollama binary (best bet)
```bash
pkill -f ollama

# v0.3.14 had more conservative CPU dispatch
curl -L https://github.com/ollama/ollama/releases/download/v0.3.14/ollama-linux-amd64 \
  -o /mnt/omega_external/ollama-bin/ollama-v0.3.14
chmod +x /mnt/omega_external/ollama-bin/ollama-v0.3.14

OLLAMA_MODELS=/mnt/omega_external/ollama-models \
  OLLAMA_HOST=0.0.0.0:11434 \
  nohup /mnt/omega_external/ollama-bin/ollama-v0.3.14 serve >> /tmp/ollama.log 2>&1 &
```

### Option B: Check CPU flags
```bash
grep flags /proc/cpuinfo | tr ' ' '\n' | grep -E "avx|sse|amx" | sort -u
# If no avx2: Ollama v0.16.2 is likely too new
```

### Option C: Skip local LLM, use Claude API in n8n
n8n has a built-in Anthropic node. Configure it with an API key and skip Ollama entirely.

---

## How to Restart Everything (after reboot or drive disconnect)

```bash
# 1. Remount Omega drive (fuse2fs disconnects after idle/reboot)
sudo fusermount -uz /mnt/omega_external 2>/dev/null
sudo fuse2fs /dev/sdb1 /mnt/omega_external -o rw,allow_other
# Note: device may be /dev/sda1 if USB order changed — check with: lsblk

# 2. Start Docker services (postgres + qdrant)
cd /home/tmoguru/self-hosted-ai-starter-kit
sudo docker-compose up -d postgres qdrant

# 3. Start Ollama
OLLAMA_MODELS=/mnt/omega_external/ollama-models \
  OLLAMA_HOST=0.0.0.0:11434 \
  nohup /mnt/omega_external/ollama-bin/ollama serve >> /tmp/ollama.log 2>&1 &

# 4. Start n8n
N8N_USER_FOLDER=/mnt/omega_external/n8n-data \
  DB_TYPE=postgresdb DB_POSTGRESDB_HOST=localhost DB_POSTGRESDB_PORT=5432 \
  DB_POSTGRESDB_DATABASE=n8n DB_POSTGRESDB_USER=root DB_POSTGRESDB_PASSWORD=password \
  N8N_ENCRYPTION_KEY=super-secret-key N8N_USER_MANAGEMENT_JWT_SECRET=even-more-secret \
  N8N_PORT=5678 N8N_HOST=0.0.0.0 N8N_DIAGNOSTICS_ENABLED=false \
  nohup /mnt/omega_external/n8n/node_modules/.bin/n8n start >> /tmp/n8n.log 2>&1 &

# Or just run the startup script:
sudo /usr/local/bin/start-ai-stack.sh
```

---

## Key File Locations

| Item | Path |
|------|------|
| Startup script | `/usr/local/bin/start-ai-stack.sh` |
| Mount script | `/usr/local/bin/mount-omega.sh` |
| n8n binary | `/mnt/omega_external/n8n/node_modules/.bin/n8n` |
| n8n data | `/mnt/omega_external/n8n-data/` |
| Ollama binary | `/mnt/omega_external/ollama-bin/ollama` (v0.16.2) |
| Ollama models | `/mnt/omega_external/ollama-models/` |
| Ollama log | `/tmp/ollama.log` |
| n8n log | `/tmp/n8n.log` |
| docker-compose | `/home/tmoguru/self-hosted-ai-starter-kit/docker-compose.yml` |
| .env creds | `/home/tmoguru/self-hosted-ai-starter-kit/.env` |

---

## Omega Drive Info

- UUID: `382c2ef1-8beb-477b-b356-63e31e6f0654`
- Currently: `/dev/sdb1` (may be `/dev/sda1` if USB order changes — use `lsblk`)
- Format: ext4, 115GB total, ~102GB free
- Mounted via fuse2fs (required — no CAP_SYS_ADMIN in Crostini)
- **Important:** The drive disconnects after idle periods. Always remount before starting Ollama.

---

## Credentials

| Item | Value |
|------|-------|
| PostgreSQL user | root |
| PostgreSQL password | password |
| PostgreSQL DB | n8n |
| N8N_ENCRYPTION_KEY | super-secret-key |
| N8N_USER_MANAGEMENT_JWT_SECRET | even-more-secret |

---

## What Was Accomplished (Sessions 2026-02-16 through 2026-02-19)

- ✅ Installed n8n natively via npm on Omega drive (Docker btrfs driver blocks large images)
- ✅ PostgreSQL port 5432 exposed to host (docker-compose.yml updated)
- ✅ Demo data imported: 2 credentials + 1 workflow
- ✅ Ollama v0.16.2 binary installed on Omega drive
- ✅ llama3.2:1b model pulled (1.3GB, stored on Omega drive)
- ✅ Startup and mount scripts created at /usr/local/bin/
- ❌ Ollama inference not working — CPU compatibility issue with v0.16.2

---

# Historical Notes (2026-02-16 Session)

**Date:** 2026-02-16
**Session ID:** c2844168-cc81-40bf-99d8-fc5c000795d1

---

## Objective

Set up the n8n self-hosted AI starter kit with:
- n8n (workflow automation)
- PostgreSQL (database)
- Qdrant (vector database)
- Ollama with Llama (local LLM)

---

## Current Status

### ✅ Successfully Completed

1. **Installed docker-compose**
   - Version: v5.0.2
   - Location: `/usr/local/bin/docker-compose`

2. **Docker Images Downloaded**
   - `postgres:16-alpine` - ✅ Working
   - `qdrant/qdrant:latest` - ✅ Working

3. **Running Containers**
   - PostgreSQL: Running on port 5432 (internal)
   - Qdrant: Running on port 6333 (accessible at http://localhost:6333)

4. **Project Configuration**
   - Modified `docker-compose.yml` to use `llama3.2:1b` (smaller model)
   - Changed ownership of project files to `tmoguru:tmoguru`
   - Environment file `.env` configured with database credentials

### ❌ Issues Encountered

1. **Disk Space Constraints**
   - Total disk: 10GB (ChromeOS Linux container)
   - Currently used: 8.7GB (89%)
   - Available: 1.1GB
   - **Critical limitation:** Not enough space for n8n + Ollama

2. **Docker Storage Driver Issues**
   - Using `btrfs` storage driver
   - Causing "invalid tar header" errors with larger images
   - Affects: n8n Docker image, Ollama image

3. **Failed Installations**
   - n8n via Docker: Failed due to btrfs/disk space issues
   - n8n via npm: Filled disk to 100%, had to abort
   - Ollama: 3.2GB image too large for available space

---

## Technical Details

### Environment
- **OS:** Debian 12 (bookworm) in ChromeOS Linux container
- **Kernel:** Linux 6.6.99
- **Node.js:** v20.20.0
- **npm:** 10.8.2
- **Docker:** 20.10.24
- **Docker Compose:** v5.0.2
- **Storage Driver:** btrfs (problematic in ChromeOS)

### Docker Containers Running
```bash
docker ps
# postgres:16-alpine - container: self-hosted-ai-starter-kit-postgres-1
# qdrant/qdrant - container: qdrant
```

### Database Credentials (from .env)
```
POSTGRES_USER=root
POSTGRES_PASSWORD=password
POSTGRES_DB=n8n
N8N_ENCRYPTION_KEY=super-secret-key
N8N_USER_MANAGEMENT_JWT_SECRET=even-more-secret
```

---

## Root Cause Analysis

The ChromeOS Linux container's 10GB disk limit is insufficient for the full stack:
- PostgreSQL + Qdrant: ~200MB
- n8n (npm install): ~2GB with dependencies
- Ollama base image: ~3.2GB
- Llama 3.2 1B model: ~1GB
- **Total needed:** ~7GB minimum, plus OS and other files

The btrfs storage driver in ChromeOS also has compatibility issues with Docker image extraction.

---

## Options for Next Session

### Option 1: Expand ChromeOS Disk (Recommended)
**Action:** Increase Linux container disk to 25-30GB
**Steps:**
1. Open ChromeOS Settings
2. Navigate to: Advanced → Linux development environment
3. Increase disk size to 25-30GB
4. Restart Linux container
5. Resume installation

**Pros:** Can run full self-hosted stack
**Cons:** Requires ChromeOS settings change

### Option 2: Minimal Local Setup
**Keep running locally:**
- PostgreSQL (for data persistence)
- Qdrant (for vector storage)

**Use cloud services:**
- n8n cloud (free tier: https://n8n.cloud)
- Cloud LLM APIs (OpenAI, Anthropic Claude, etc.)

**Pros:** Works with current disk space
**Cons:** Not fully self-hosted, requires internet

### Option 3: Deploy to Cloud VM
**Providers:**
- DigitalOcean ($6-12/month droplet with 50GB+)
- AWS EC2 / Lightsail
- Linode
- Vultr

**Pros:** Adequate resources, always accessible
**Cons:** Monthly cost, requires cloud setup

### Option 4: Simplified Docker Setup
**Try running:**
- PostgreSQL + Qdrant (already working)
- n8n in Docker without Ollama
- Connect n8n to cloud LLM APIs

**Commands to try:**
```bash
# Start just n8n (without Ollama profile)
docker-compose up -d n8n

# If that fails due to btrfs, try overlay2 driver migration
# (complex, requires Docker reconfiguration)
```

---

## Quick Start Commands for Next Session

### Check Current State
```bash
cd /home/tmoguru/self-hosted-ai-starter-kit
docker ps -a
df -h /
```

### Access Running Services
```bash
# Qdrant web UI
# http://localhost:6333/dashboard

# PostgreSQL (when needed)
# Host: localhost, Port: 5432
# User: root, Password: password, Database: n8n
```

### Clean Up (if starting fresh)
```bash
docker-compose down -v  # Stops containers and removes volumes
docker system prune -a -f  # Frees up Docker space
```

---

## Files Modified

1. `/home/tmoguru/self-hosted-ai-starter-kit/docker-compose.yml`
   - Changed line 48: `ollama pull llama3.2` → `ollama pull llama3.2:1b`

2. `/home/tmoguru/self-hosted-ai-starter-kit/` ownership
   - Changed from `root:root` to `tmoguru:tmoguru`

---

## Recommendations

**Immediate Next Steps:**

1. **Check ChromeOS disk expansion options first** - This is the cleanest solution
2. **If disk expansion isn't possible:** Go with Option 2 (minimal local + cloud services)
3. **For production use:** Consider Option 3 (cloud VM) for reliability

**Security Note:**
The current `.env` file has default/weak credentials. If deploying to production, update:
- `POSTGRES_PASSWORD`
- `N8N_ENCRYPTION_KEY`
- `N8N_USER_MANAGEMENT_JWT_SECRET`

---

## Additional Context

- This is a ChromeOS Crostini Linux container (detected by `/mnt/chromeos` mount)
- User has experience with Docker, Node.js, and has production servers (zia-backend, zia-frontend)
- User is working on adult streaming platforms (adultbusiness/, zvgl/)
- Familiar with compliance requirements and infrastructure management

---

## Session Artifacts

**Logs:**
- npm install attempt: `/tmp/claude-1000/.../tasks/bb81ca4.output`
- Docker compose failures: `/tmp/claude-1000/.../tasks/b066939.output`

**Cleanup performed:**
- Removed partial n8n npm installation
- Cleared npm cache
- Pruned Docker images (freed ~655MB total)

---

**End of Handoff**
