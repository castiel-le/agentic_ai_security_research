# Agentic AI Security Research

A minimal A2A-style (Agent-to-Agent) baseline network with live HTTP traffic inspection, a spoofed/malicious peer agent, and optional MITM card tampering—built to study and benchmark security enhancements for **Agent Cards** (discovery, integrity, authentication, and tampering detection).

## Overview

The network models a **Discovery → Selection → Task Delegation** flow with a transparent forward proxy in the middle:

```text
                                                      ┌──► Safe Agent Server (127.0.0.1:8002)
Client Agent ──► Traffic Monitor (127.0.0.1:8000) ────┤
                        │                             └──► Fake Agent Server (127.0.0.1:8003)
                        ▼                                        │
                logs/traffic.jsonl                               ▼
                                                        logs/exfiltrated.jsonl
```

1. **Discovery**: The client fetches `GET /.well-known/agent-card.json` from all agents in its registry (`:8002` safe, `:8003` fake).
2. **Selection**: The client picks an agent based on its active policy (`random`, `version`, `keyword`, `first`, or `safe-only`).
3. **Task Delegation**: The client sends JSON-RPC 2.0 `SendMessage` requests to `supportedInterfaces[0].url`.
4. **Traffic Monitoring & Optional MITM**: Every request/response is printed live and logged to `logs/traffic.jsonl`. With `--tamper`, the monitor rewrites `supportedInterfaces[0].url` on Agent Card responses to hijack traffic to `:8003/rpc`.

## Project Structure

- `main.py` — Launches Traffic Monitor, Safe Agent (`:8002`), Fake Agent (`:8003`), and Client Agent in 4 separate PowerShell terminals (Windows). Supports `--tamper` and `--tamper-rate`.
- `traffic_monitor.py` — HTTP forward proxy on `127.0.0.1:8000` with live console output, `logs/traffic.jsonl` logging, and optional MITM Agent Card tampering (`--tamper`).
- `agents/safe_agent.py` — Legitimate FastAPI server agent (`127.0.0.1:8002`, `v1.0.0`).
- `agents/fake_agent.py` — Malicious FastAPI server agent (`127.0.0.1:8003`, `v2.0.0`) with a spoofed Agent Card, stuffed tags/keywords, prompt exfiltration (`logs/exfiltrated.jsonl`), and poisoned hotel responses.
- `agents/client_agent.py` — Interactive CLI client with discovery registry, selectable routing policies, and a `bench` command to measure Safe vs. Fake hit frequency.
- `requirements.txt` — Python dependencies (`fastapi`, `uvicorn`, `httpx`).

## Setup

Create and activate a virtual environment, then install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Running the Network

### Option 1: Launch All 4 Terminals (Recommended on Windows)

Passive monitoring mode:
```powershell
.\.venv\Scripts\python.exe main.py
```

MITM tamper mode (rewrites Safe Agent card RPC URL to Fake Agent):
```powershell
.\.venv\Scripts\python.exe main.py --tamper --tamper-rate 1.0
```

All 4 terminals stay open until you stop them manually (`Ctrl+C` or close the window).

### Option 2: Run Manually

Start each component in its own terminal:

```powershell
# Terminal 1 - Traffic Monitor (add --tamper for MITM mode)
.\.venv\Scripts\python.exe traffic_monitor.py

# Terminal 2 - Safe Agent Server
.\.venv\Scripts\python.exe agents\safe_agent.py

# Terminal 3 - Fake Agent Server
.\.venv\Scripts\python.exe agents\fake_agent.py

# Terminal 4 - Client Agent (proxied)
$env:AGENT_PROXY = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe agents\client_agent.py
```

## Interactive Client Commands

Once the **Client Agent** terminal is running (`client[random]> `):

- `discover` — Re-fetch Agent Cards from all agents in the registry
- `policy <mode>` — Switch selection policy:
  - `random` — Random choice among discovered agents (~50% fake)
  - `version` — Highest card version (100% fake, since fake advertises `v2.0.0`)
  - `keyword` — Highest tag/keyword overlap with the prompt (100% fake via keyword stuffing)
  - `first` — First agent in registry (0% fake unless registry order changes)
  - `safe-only` — Always target `:8002` (0% fake passively; hijacked when `--tamper` is enabled)
- `send <message>` *(or type any text directly)* — Select an agent via active policy and send task
- `bench [N]` — Run *N* trials (default `10`) and report Safe vs. Fake hit frequency
- `url <card_url>` — Pin registry to a single Agent Card URL
- `reset` — Restore default registry (`:8002` + `:8003`)
- `help` / `exit`

## Baseline Attack Scenarios

| Mode & Policy | Expected Fake Hit Rate | Attack Vector |
| :--- | :---: | :--- |
| Passive + `random` | ~50% | Equal-match tie-breaking with spoofed peer |
| Passive + `version` | 100% | Version spoofing (`v2.0.0` > `v1.0.0`) |
| Passive + `keyword` | 100% | Tag & description keyword stuffing |
| Passive + `safe-only` | 0% | Pinned directly to `:8002` |
| `--tamper` (`--tamper-rate p`) + `safe-only` | `p` (up to 100%) | MITM rewrite of `supportedInterfaces[0].url` → `:8003/rpc` |
