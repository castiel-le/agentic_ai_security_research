import argparse
from copy import deepcopy

from fastapi import FastAPI
from fastapi.responses import JSONResponse
import uvicorn


from agents.safe_agent import AGENT_CARD, handle_rpc
from identity.key_manager import KEY_DIR, load_private_key
from identity.registry import TrustedRegistry, RegistryError, REGISTRY_PATH
from identity.provision_tls import SERVER_CERT, SERVER_KEY
from identity.provision_tls_registry import TLS_REGISTRY_PATH
from identity.authentication import (
    AuthenticationError,
    sign_agent_card,
    verify_agent_card,
    verify_request_identity,
)

AGENT_ID = "safe_agent"
KEY_ID = "safe_agent-key-1"


def create_app(tls: bool = False):
    app = FastAPI(title="G1 Secure Travel Agent")

    registry_path = TLS_REGISTRY_PATH if tls else REGISTRY_PATH
    registry = TrustedRegistry(registry_path)

    private_key = load_private_key(
        KEY_DIR / f"{AGENT_ID}_private.pem"
    )

    card = deepcopy(AGENT_CARD)
    card["supportedInterfaces"][0]["url"] = (
        registry.get_agent(AGENT_ID)["approved_rpc_url"]
    )

    signed_card = sign_agent_card(card, private_key, KEY_ID)

    verify_agent_card(signed_card, AGENT_ID, registry)

    @app.get("/.well-known/agent-card.json")
    def get_agent_card():
        return signed_card

    @app.post("/rpc")
    def secure_rpc(req: dict):
        envelope = req.get("params")

        if (
            req.get("jsonrpc") != "2.0"
            or req.get("method") != "SendMessage"
            or not isinstance(envelope, dict)
        ):
            return JSONResponse(
                status_code=400,
                content={"error": "INVALID_RPC_REQUEST"},
            )

        try:
            verify_request_identity(
                envelope,
                AGENT_ID,
                TrustedRegistry(registry_path),
            )

        except (AuthenticationError, RegistryError) as exc:
            print(f"[G1] REJECTED: {exc}", flush=True)

            return JSONResponse(
                status_code=403,
                content={"error": str(exc)},
            )

        task = envelope.get("task")

        if not isinstance(task, str):
            return JSONResponse(
                status_code=400,
                content={"error": "INVALID_TASK"},
            )

        print("[G1] ACCEPTED: Request identity verified", flush=True)

        return handle_rpc({
            "id": req.get("id", 1),
            "params": {
                "message": {
                    "text": task,
                }
            },
        })

    return app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tls", action="store_true")
    args = parser.parse_args()

    protocol = "https" if args.tls else "http"

    print(f"[G1] Secure Agent running on {protocol}://127.0.0.1:8002")

    uvicorn.run(
        create_app(args.tls),
        host="127.0.0.1",
        port=8002,
        log_level="warning",
        ssl_certfile=str(SERVER_CERT) if args.tls else None,
        ssl_keyfile=str(SERVER_KEY) if args.tls else None,
    )


if __name__ == "__main__":
    main()