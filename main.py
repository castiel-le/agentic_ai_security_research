import subprocess
import sys
import time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent
SERVER_SCRIPT = ROOT / "agents" / "safe_agent.py"
CLIENT_SCRIPT = ROOT / "agents" / "client_agent.py"
HEALTH_URL = "http://127.0.0.1:8002/.well-known/agent-card.json"


def _ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def open_terminal(title: str, script: Path) -> subprocess.Popen:
    cmd = (
        f"$Host.UI.RawUI.WindowTitle = {_ps_quote(title)}; "
        f"& {_ps_quote(sys.executable)} {_ps_quote(str(script))}"
    )
    return subprocess.Popen(
        ["powershell", "-NoExit", "-Command", cmd],
        cwd=str(ROOT),
        creationflags=subprocess.CREATE_NEW_CONSOLE,
    )


def wait_for_server(server: subprocess.Popen, url: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"Server terminal exited early with code {server.returncode}")
        try:
            resp = httpx.get(url, timeout=0.5)
            if resp.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"Server did not become ready at {url} within {timeout}s")


def main() -> int:
    print("Starting Safe Agent server in a new terminal...")
    server = open_terminal("Safe Agent Server", SERVER_SCRIPT)
    wait_for_server(server, HEALTH_URL)

    print("Server is ready. Starting Client Agent in a new terminal...")
    open_terminal("Client Agent", CLIENT_SCRIPT)

    print("Both terminals launched. Close them or press Ctrl+C in the server window to stop.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
