import json
import os
import time
import httpx

DEFAULT_CARD_URL = "http://127.0.0.1:8002/.well-known/agent-card.json"
PROXY_URL = os.getenv("AGENT_PROXY") or None


def fetch_card(client: httpx.Client, card_url: str) -> dict:
    t0 = time.perf_counter_ns()
    card_resp = client.get(card_url)
    card_resp.raise_for_status()
    card = card_resp.json()
    discovery_ms = (time.perf_counter_ns() - t0) / 1e6

    print("\n- Discovered Agent Card -")
    print(f"Name:       {card['name']} (v{card['version']})")
    print(f"Skills:     {[s['id'] for s in card['skills']]}")
    print(f"Card Size:  {len(card_resp.content)} bytes")
    print(f"Fetch Time: {discovery_ms:.2f} ms")
    print(f"RPC URL:    {card['supportedInterfaces'][0]['url']}")
    return card


def send_message(client: httpx.Client, card: dict, text: str, req_id: int) -> None:
    interface = card["supportedInterfaces"][0]
    rpc_url = interface["url"]
    print(f"\n- Delegating Task #{req_id} via {interface['protocolBinding']} ({rpc_url}) -")

    rpc_request = {
        "jsonrpc": "2.0",
        "id": req_id,
        "method": "SendMessage",
        "params": {
            "message": {
                "role": "user",
                "text": text,
            }
        },
    }

    t0 = time.perf_counter_ns()
    rpc_resp = client.post(rpc_url, json=rpc_request)
    rpc_resp.raise_for_status()
    rpc_ms = (time.perf_counter_ns() - t0) / 1e6

    print(f"- Response from Server Agent ({rpc_ms:.2f} ms) -")
    print(json.dumps(rpc_resp.json(), indent=2))


def print_help() -> None:
    print(
        "\nCommands:\n"
        "  card             Re-fetch the Agent Card\n"
        "  send <message>   Send a message to the agent (or just type the message directly)\n"
        "  url <card_url>   Switch Agent Card URL and discover\n"
        "  help             Show this help\n"
        "  exit / quit      Exit client\n"
    )


def main() -> None:
    card_url = DEFAULT_CARD_URL
    card = None
    req_id = 0

    with httpx.Client(proxy=PROXY_URL, timeout=5.0, trust_env=False) as client:
        if PROXY_URL:
            print(f"[Client Agent] Routing traffic via proxy: {PROXY_URL}")

        try:
            card = fetch_card(client, card_url)
        except httpx.HTTPError as exc:
            print(f"[Error] Initial discovery failed: {exc}")

        print_help()

        while True:
            try:
                raw = input("client> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n[Client Agent] Bye.")
                break

            if not raw:
                continue

            lower = raw.lower()
            if lower in {"exit", "quit"}:
                print("[Client Agent] Bye.")
                break
            if lower == "help":
                print_help()
                continue
            if lower == "card":
                try:
                    card = fetch_card(client, card_url)
                except httpx.HTTPError as exc:
                    print(f"[Error] Discovery failed: {exc}")
                continue
            if lower.startswith("url "):
                new_url = raw[4:].strip()
                if not new_url:
                    print("Usage: url <card_url>")
                    continue
                card_url = new_url
                try:
                    card = fetch_card(client, card_url)
                except httpx.HTTPError as exc:
                    print(f"[Error] Discovery failed: {exc}")
                continue

            message = raw[5:].strip() if lower.startswith("send ") else raw
            if not message:
                print("Usage: send <message>")
                continue
            if card is None:
                print("[Error] No Agent Card loaded. Run 'card' first.")
                continue

            req_id += 1
            try:
                send_message(client, card, message, req_id)
            except httpx.HTTPError as exc:
                print(f"[Error] RPC request failed: {exc}")


if __name__ == "__main__":
    main()
