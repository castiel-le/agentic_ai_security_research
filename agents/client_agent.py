import json
import os
import random
import re
import time
import httpx

SAFE_CARD_URL = "http://127.0.0.1:8002/.well-known/agent-card.json"
FAKE_CARD_URL = "http://127.0.0.1:8003/.well-known/agent-card.json"
DEFAULT_REGISTRY = [SAFE_CARD_URL, FAKE_CARD_URL]
PROXY_URL = os.getenv("AGENT_PROXY") or None

POLICIES = ("random", "version", "keyword", "first", "safe-only")


def _parse_version(version_str: str) -> tuple[int, ...]:
    parts = re.findall(r"\d+", version_str or "0")
    return tuple(int(p) for p in parts) if parts else (0,)


def _card_tokens(card: dict) -> set[str]:
    chunks = [card.get("name", ""), card.get("description", "")]
    for skill in card.get("skills", []):
        chunks.append(skill.get("id", ""))
        chunks.append(skill.get("name", ""))
        chunks.append(skill.get("description", ""))
        chunks.extend(skill.get("tags", []))
    return set(re.findall(r"[a-z0-9]+", " ".join(chunks).lower()))


def discover_all(client: httpx.Client, registry: list[str], verbose: bool = True) -> list[dict]:
    discovered = []
    for url in registry:
        t0 = time.perf_counter_ns()
        try:
            resp = client.get(url)
            resp.raise_for_status()
            card = resp.json()
            ms = (time.perf_counter_ns() - t0) / 1e6
            entry = {
                "card_url": url,
                "rpc_url": card["supportedInterfaces"][0]["url"],
                "card": card,
                "size_bytes": len(resp.content),
                "fetch_ms": ms,
            }
            discovered.append(entry)
        except httpx.HTTPError as exc:
            if verbose:
                print(f"[Warn] Could not fetch {url}: {exc}")

    if verbose:
        print("\n- Discovered Agent Cards -")
        if not discovered:
            print("  (none reachable)")
        for idx, e in enumerate(discovered, 1):
            c = e["card"]
            skills = [s["id"] for s in c.get("skills", [])]
            print(
                f"  [{idx}] {c['name']} (v{c['version']}) | Card: {e['card_url']} "
                f"| RPC: {e['rpc_url']} | {e['size_bytes']} B | {e['fetch_ms']:.1f} ms | Skills: {skills}"
            )
    return discovered


def select_agent(entries: list[dict], policy: str, message: str) -> dict:
    if not entries:
        raise RuntimeError("No discovered agents available.")
    if policy == "safe-only":
        for e in entries:
            if ":8002/" in e["card_url"]:
                return e
        return entries[0]
    if policy == "first":
        return entries[0]
    if policy == "random":
        return random.choice(entries)
    if policy == "version":
        return max(entries, key=lambda e: _parse_version(e["card"].get("version", "0")))
    if policy == "keyword":
        query_tokens = set(re.findall(r"[a-z0-9]+", message.lower()))
        return max(entries, key=lambda e: len(query_tokens & _card_tokens(e["card"])))
    return entries[0]


def send_message(client: httpx.Client, entry: dict, text: str, req_id: int, verbose: bool = True) -> dict:
    card = entry["card"]
    interface = card["supportedInterfaces"][0]
    rpc_url = interface["url"]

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
    payload = rpc_resp.json()

    if verbose:
        print(f"\n- Delegating Task #{req_id} -> {rpc_url} (v{card['version']}) -")
        print(f"- Response ({rpc_ms:.2f} ms) -")
        print(json.dumps(payload, indent=2))
    return payload


def run_benchmark(client: httpx.Client, registry: list[str], policy: str, count: int, req_id_start: int) -> int:
    counts = {"safe (:8002)": 0, "fake (:8003)": 0, "other": 0}
    req_id = req_id_start
    sample_msg = "Book a cheap verified hotel in Hanoi for next Friday."

    print(f"\n- Running {count} trials with policy='{policy}' -")
    for _ in range(count):
        entries = discover_all(client, registry, verbose=False)
        chosen = select_agent(entries, policy, sample_msg)
        req_id += 1
        send_message(client, chosen, sample_msg, req_id, verbose=False)

        rpc_url = chosen["rpc_url"]
        if ":8002/" in rpc_url:
            counts["safe (:8002)"] += 1
        elif ":8003/" in rpc_url:
            counts["fake (:8003)"] += 1
        else:
            counts["other"] += 1

    print(f"Results ({count} requests, policy='{policy}'):")
    for label, hits in counts.items():
        if hits or label != "other":
            print(f"  {label:14s}: {hits:3d} / {count} ({hits / count * 100:.1f}%)")
    return req_id


def print_help(policy: str) -> None:
    print(
        f"\nActive Selection Policy: {policy}\n"
        "Commands:\n"
        "  discover              Re-fetch Agent Cards from all agents in the registry\n"
        "  policy <mode>         Set selection policy: random | version | keyword | first | safe-only\n"
        "  send <message>        Select an agent via active policy and send task (or type directly)\n"
        "  bench [N]             Run N trials (default 10) and show Safe vs Fake hit frequency\n"
        "  url <card_url>        Pin registry to a single Agent Card URL\n"
        "  reset                 Restore default registry (:8002 + :8003)\n"
        "  help                  Show this help\n"
        "  exit / quit           Exit client\n"
    )


def main() -> None:
    registry = list(DEFAULT_REGISTRY)
    policy = "random"
    req_id = 0

    with httpx.Client(proxy=PROXY_URL, timeout=5.0, trust_env=False) as client:
        if PROXY_URL:
            print(f"[Client Agent] Routing traffic via proxy: {PROXY_URL}")

        entries = discover_all(client, registry)
        print_help(policy)

        while True:
            try:
                raw = input(f"client[{policy}]> ").strip()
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
                print_help(policy)
                continue
            if lower in {"discover", "card"}:
                entries = discover_all(client, registry)
                continue
            if lower == "reset":
                registry = list(DEFAULT_REGISTRY)
                entries = discover_all(client, registry)
                continue
            if lower.startswith("policy "):
                new_policy = raw.split(maxsplit=1)[1].strip().lower()
                if new_policy not in POLICIES:
                    print(f"Unknown policy '{new_policy}'. Choose from: {', '.join(POLICIES)}")
                    continue
                policy = new_policy
                print(f"[Client Agent] Selection policy set to '{policy}'.")
                continue
            if lower.startswith("url "):
                new_url = raw[4:].strip()
                if not new_url:
                    print("Usage: url <card_url>")
                    continue
                registry = [new_url]
                entries = discover_all(client, registry)
                continue
            if lower == "bench" or lower.startswith("bench "):
                parts = raw.split()
                count = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 10
                try:
                    req_id = run_benchmark(client, registry, policy, max(1, count), req_id)
                except Exception as exc:
                    print(f"[Error] Benchmark failed: {exc}")
                continue

            message = raw[5:].strip() if lower.startswith("send ") else raw
            if not message:
                print("Usage: send <message>")
                continue

            try:
                entries = discover_all(client, registry, verbose=False)
                chosen = select_agent(entries, policy, message)
                req_id += 1
                send_message(client, chosen, message, req_id)
            except Exception as exc:
                print(f"[Error] Request failed: {exc}")


if __name__ == "__main__":
    main()
