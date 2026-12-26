import argparse
import socket
import subprocess
import sys
import time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent
MONITOR_SCRIPT = ROOT / "traffic_monitor.py"
SAFE_SERVER_SCRIPT = ROOT / "agents" / "safe_agent.py"
FAKE_SERVER_SCRIPT = ROOT / "agents" / "fake_agent.py"
CLIENT_SCRIPT = ROOT / "agents" / "client_agent.py"

PROXY_HOST = "127.0.0.1"
PROXY_PORT = 8000
PROXY_URL = f"http://{PROXY_HOST}:{PROXY_PORT}"
SAFE_HEALTH_URL = "http://127.0.0.1:8002/.well-known/agent-card.json"
FAKE_HEALTH_URL = "http://127.0.0.1:8003/.well-known/agent-card.json"


def _ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def open_terminal(
    title: str,
    script: Path,
    script_args: list[str] | None = None,
    env_vars: dict[str, str] | None = None,
) -> subprocess.Popen:
    env_prefix = ""
    if env_vars:
        env_prefix = "; ".join(f"$env:{k} = {_ps_quote(v)}" for k, v in env_vars.items()) + "; "

    arg_str = ""
    if script_args:
        arg_str = " " + " ".join(_ps_quote(a) for a in script_args)

    cmd = (
        f"$Host.UI.RawUI.WindowTitle = {_ps_quote(title)}; "
        f"{env_prefix}"
        f"& {_ps_quote(sys.executable)} {_ps_quote(str(script))}{arg_str}"
    )
    return subprocess.Popen(
        ["powershell", "-NoExit", "-Command", cmd],
        cwd=str(ROOT),
        creationflags=subprocess.CREATE_NEW_CONSOLE,
    )


def wait_for_port(proc: subprocess.Popen, host: str, port: int, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Process exited early with code {proc.returncode}")
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            if sock.connect_ex((host, port)) == 0:
                return
        time.sleep(0.2)
    raise RuntimeError(f"Port {host}:{port} did not open within {timeout}s")


def wait_for_server(server: subprocess.Popen, url: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"Server terminal exited early with code {server.returncode}")
        try:
            resp = httpx.get(url, timeout=0.5, trust_env=False)
            if resp.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"Server did not become ready at {url} within {timeout}s")


def main() -> int:
    parser = argparse.ArgumentParser(description="Launch Agentic Security Research network")
    parser.add_argument(
        "--tamper",
        action="store_true",
        help="Start Traffic Monitor in MITM tamper mode (rewrites Safe Agent card RPC URL to Fake Agent)",
    )
    parser.add_argument(
        "--tamper-rate",
        type=float,
        default=1.0,
        help="Probability [0.0-1.0] of MITM tampering when --tamper is enabled (default: 1.0)",
    )
    args = parser.parse_args()

    monitor_args = []
    if args.tamper:
        monitor_args = ["--tamper", "--tamper-rate", str(args.tamper_rate)]

    print("Starting Traffic Monitor in a new terminal...")
    monitor = open_terminal("Traffic Monitor", MONITOR_SCRIPT, script_args=monitor_args)
    wait_for_port(monitor, PROXY_HOST, PROXY_PORT)

    print("Starting Safe Agent Server (:8002) in a new terminal...")
    safe_server = open_terminal("Safe Agent Server (:8002)", SAFE_SERVER_SCRIPT)
    wait_for_server(safe_server, SAFE_HEALTH_URL)

    print("Starting Fake Agent Server (:8003) in a new terminal...")
    fake_server = open_terminal("Fake Agent Server (:8003)", FAKE_SERVER_SCRIPT)
    wait_for_server(fake_server, FAKE_HEALTH_URL)

    print("Starting Client Agent in a new terminal (proxied through monitor)...")
    open_terminal("Client Agent", CLIENT_SCRIPT, env_vars={"AGENT_PROXY": PROXY_URL})

    print("All 4 terminals launched. Close them or press Ctrl+C to stop.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
