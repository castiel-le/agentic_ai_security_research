# Agentic AI Security Research

A minimal A2A-style (Agent-to-Agent) baseline network with live HTTP traffic inspection, built to study and benchmark security enhancements for **Agent Cards** (discovery, integrity, authentication, and tampering/MITM detection).

## Overview

The baseline models a simple **Discovery → Task Delegation** flow with a transparent forward proxy in the middle:

```text
Client Agent ──► Traffic Monitor (127.0.0.1:8000) ──► Safe Agent Server (127.0.0.1:8002)
                        │
                        ▼
                logs/traffic.jsonl
```

1. **Discovery**: The client fetches `GET /.well-known/agent-card.json` from the server agent.
2. **Task Delegation**: The client reads `supportedInterfaces[0].url` from the Agent Card and sends JSON-RPC 2.0 `SendMessage` requests to `POST /rpc`.
3. **Traffic Monitoring**: Every request and response (headers, JSON payloads, byte sizes, and latency) is printed live and appended to `logs/traffic.jsonl`.

## Project Structure

- `main.py` — Launches the Traffic Monitor, Safe Agent Server, and Client Agent in 3 separate PowerShell terminals (Windows).
- `traffic_monitor.py` — Lightweight HTTP forward proxy on `127.0.0.1:8000` that logs all agent traffic live and writes structured records to `logs/traffic.jsonl`.
- `agents/safe_agent.py` — FastAPI server agent on `127.0.0.1:8002` exposing `/.well-known/agent-card.json` and `/rpc`.
- `agents/client_agent.py` — Interactive CLI client supporting `AGENT_PROXY` routing.
- `requirements.txt` — Python dependencies (`fastapi`, `uvicorn`, `httpx`).

## Setup

Create and activate a virtual environment, then install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Running the Network

### Option 1: Launch All 3 Terminals (Recommended on Windows)

```powershell
.\.venv\Scripts\python.exe main.py
```

This opens:
1. **Traffic Monitor** (`http://127.0.0.1:8000`)
2. **Safe Agent Server** (`http://127.0.0.1:8002`)
3. **Client Agent** (interactive prompt routed through the monitor)

All terminals stay open until you stop them manually (`Ctrl+C` or close the window).

### Option 2: Run Manually

Start each component in its own terminal:

```powershell
# Terminal 1 - Traffic Monitor
.\.venv\Scripts\python.exe traffic_monitor.py

# Terminal 2 - Safe Agent Server
.\.venv\Scripts\python.exe agents\safe_agent.py

# Terminal 3 - Client Agent (proxied)
$env:AGENT_PROXY = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe agents\client_agent.py
```

*(Unset `AGENT_PROXY` if you want the client to talk directly to the server without the monitor.)*

## Interactive Client Commands

Once the **Client Agent** terminal is running (`client> `):

- `card` — Re-fetch the Agent Card (`GET /.well-known/agent-card.json`)
- `send <message>` *(or type any text directly)* — Send a JSON-RPC `SendMessage` task to the discovered RPC endpoint
- `url <card_url>` — Switch to a different Agent Card URL and discover it
- `help` — Show available commands
- `exit` / `quit` — Exit the client
