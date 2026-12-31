import json

from identity.key_manager import (
    KEY_DIR,
    load_public_key,
    public_key_to_pem,
)
from identity.registry import REGISTRY_PATH


def provision_registry():
    agents = {}

    for agent_id, rpc_url in [
        ("safe_agent", "http://127.0.0.1:8002/rpc"),
        ("client_agent", None),
    ]:
        public_key = load_public_key(
            KEY_DIR / f"{agent_id}_public.pem"
        )

        agents[agent_id] = {
            "key_id": f"{agent_id}-key-1",
            "public_key_pem": public_key_to_pem(public_key).decode("utf-8"),
            "enabled": True,
            "approved_rpc_url": rpc_url,
        }

    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)

    with REGISTRY_PATH.open("x", encoding="utf-8") as f:
        json.dump({"agents": agents}, f, indent=4)

    print(f"Trusted Registry created: {REGISTRY_PATH}")


if __name__ == "__main__":
    provision_registry()