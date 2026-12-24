import json
import time
import httpx

CARD_URL = "http://127.0.0.1:8002/.well-known/agent-card.json"


def main():
    # 1. Discovery: Fetch Agent Card
    t0 = time.perf_counter_ns()
    card_resp = httpx.get(CARD_URL, timeout=5.0)
    card_resp.raise_for_status()
    card = card_resp.json()
    discovery_ms = (time.perf_counter_ns() - t0) / 1e6

    print("- Discovered Agent Card -")
    print(f"Name:       {card['name']} (v{card['version']})")
    print(f"Skills:     {[s['id'] for s in card['skills']]}")
    print(f"Card Size:  {len(card_resp.content)} bytes")
    print(f"Fetch Time: {discovery_ms:.2f} ms")

    # 2. Protocol Selection: Pick index 0 from supportedInterfaces
    interface = card["supportedInterfaces"][0]
    rpc_url = interface["url"]
    print(f"\n- Delegating Task via {interface['protocolBinding']} ({rpc_url}) -")

    rpc_request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "SendMessage",
        "params": {
            "message": {
                "role": "user",
                "text": "Book a hotel in Hanoi for next Friday.",
            }
        },
    }

    rpc_resp = httpx.post(rpc_url, json=rpc_request, timeout=5.0)
    rpc_resp.raise_for_status()

    print("- Response from Server Agent -")
    print(json.dumps(rpc_resp.json(), indent=2))


if __name__ == "__main__":
    main()
