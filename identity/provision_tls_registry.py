import json
import hashlib

from identity.registry import REGISTRY_PATH
from identity.provision_tls import CA_CERT


TLS_REGISTRY_PATH = REGISTRY_PATH.with_name("registry_tls.json")


def provision_tls_registry():
    data = json.loads(
        REGISTRY_PATH.read_text(encoding="utf-8")
    )

    safe_agent = data["agents"]["safe_agent"]

    safe_agent["approved_rpc_url"] = (
        "https://127.0.0.1:8002/rpc"
    )

    safe_agent["tls_ca_sha256"] = hashlib.sha256(
        CA_CERT.read_bytes()
    ).hexdigest()

    with TLS_REGISTRY_PATH.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

    print(f"TLS Registry created: {TLS_REGISTRY_PATH}")


if __name__ == "__main__":
    provision_tls_registry()