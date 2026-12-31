import argparse
import json

import httpx

import hashlib
import ssl

from identity.provision_tls import CA_CERT
from identity.provision_tls_registry import TLS_REGISTRY_PATH

from identity.key_manager import KEY_DIR, load_private_key
from identity.registry import TrustedRegistry, RegistryError
from identity.authentication import (
    AuthenticationError,
    sign_request,
    verify_agent_card,
)


CLIENT_ID = "client_agent"
KEY_ID = "client_agent-key-1"

SAFE_CARD_URL = "http://127.0.0.1:8002/.well-known/agent-card.json"
FAKE_CARD_URL = "http://127.0.0.1:8003/.well-known/agent-card.json"


def discover(http, registry, candidates):
    verified_agents = []

    for agent_id, card_url in candidates:
        try:
            response = http.get(card_url)
            response.raise_for_status()
            card = response.json()

            verify_agent_card(card, agent_id, registry)

            verified_agents.append((agent_id, card))
            print(f"[G1] ACCEPTED CARD: {agent_id}")

        except (
            AuthenticationError,
            RegistryError,
            httpx.HTTPError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
        ) as exc:
            print(f"[G1] REJECTED CARD: {agent_id} - {exc}")

    return verified_agents


def send_task(http, agent_id, card, task):
    private_key = load_private_key(
        KEY_DIR / f"{CLIENT_ID}_private.pem"
    )

    envelope = {
        "sender_id": CLIENT_ID,
        "sender_key_id": KEY_ID,
        "recipient_id": agent_id,
        "task": task,
    }

    signed_envelope = sign_request(envelope, private_key)

    rpc_request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "SendMessage",
        "params": signed_envelope,
    }

    rpc_url = card["supportedInterfaces"][0]["url"]

    response = http.post(rpc_url, json=rpc_request)

    print(f"[G1] HTTP Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2))

    return response.is_success


def create_tls_context(registry):
    entry = registry.get_agent("safe_agent")

    ca_data = CA_CERT.read_bytes()
    actual_hash = hashlib.sha256(ca_data).hexdigest()

    if actual_hash != entry["tls_ca_sha256"]:
        raise AuthenticationError("TLS_CA_MISMATCH")

    context = ssl.create_default_context(
        cadata=ca_data.decode("ascii")
    )

    context.minimum_version = ssl.TLSVersion.TLSv1_2

    return context


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--tls", action="store_true")
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--include-fake", action="store_true")
    parser.add_argument(
        "--task",
        default="Find a hotel in Hanoi",
    )

    args = parser.parse_args()

    if args.tls and (args.proxy or args.include_fake):
        parser.error("TLS mode requires direct Safe Agent communication")

    if args.tls:
        registry = TrustedRegistry(TLS_REGISTRY_PATH)
        tls_context = create_tls_context(registry)

        candidates = [
            (
                "safe_agent",
                "https://127.0.0.1:8002/.well-known/agent-card.json",
            ),
        ]

    else:
        registry = TrustedRegistry()
        tls_context = True

        candidates = [
            ("safe_agent", SAFE_CARD_URL),
        ]

        if args.include_fake:
            candidates.append(("fake_agent", FAKE_CARD_URL))

    with httpx.Client(
        proxy=args.proxy,
        verify=tls_context,
        trust_env=False,
        timeout=10,
        follow_redirects=False,
    ) as http:

        verified_agents = discover(http, registry, candidates)

        if not verified_agents:
            print("[G1] BLOCKED: No trusted agent available")
            return 1

        agent_id, card = verified_agents[0]

        print(f"[G1] Sending signed request to {agent_id}")

        success = send_task(http, agent_id, card, args.task)

        return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())