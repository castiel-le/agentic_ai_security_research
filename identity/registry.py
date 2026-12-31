import json
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PublicKey,
)

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "config" / "registry.json"


class RegistryError(Exception):
    pass


class TrustedRegistry:
    def __init__(self, path: Path = REGISTRY_PATH):
        self.agents = json.loads(
            path.read_text(encoding="utf-8")
        )["agents"]

    def get_agent(self, agent_id: str) -> dict:
        entry = self.agents.get(agent_id)

        if entry is None:
            raise RegistryError("UNKNOWN_AGENT")

        if entry.get("enabled") is not True:
            raise RegistryError("AGENT_DISABLED")

        return entry

    def resolve_public_key(
        self,
        agent_id: str,
        key_id: str,
    ) -> Ed25519PublicKey:

        entry = self.get_agent(agent_id)

        if entry["key_id"] != key_id:
            raise RegistryError("KEY_ID_MISMATCH")

        key = serialization.load_pem_public_key(
            entry["public_key_pem"].encode("utf-8")
        )

        if not isinstance(key, Ed25519PublicKey):
            raise RegistryError("INVALID_KEY_TYPE")

        return key