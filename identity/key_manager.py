from pathlib import Path
import os
import re

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

KEY_DIR = Path(os.environ["LOCALAPPDATA"]) / "VADResearch" / "keys"


def generate_keypair() -> tuple[Ed25519PrivateKey, Ed25519PublicKey]:
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    return private_key, public_key


def public_key_to_pem(public_key: Ed25519PublicKey) -> bytes:
    return public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )


def load_private_key(path: Path) -> Ed25519PrivateKey:
    key = serialization.load_pem_private_key(
        path.read_bytes(),
        password=None,
    )

    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("Expected an Ed25519 private key")

    return key


def load_public_key(path: Path) -> Ed25519PublicKey:
    key = serialization.load_pem_public_key(path.read_bytes())

    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("Expected an Ed25519 public key")

    return key


def create_agent_keypair(agent_id: str) -> tuple[Path, Path]:
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", agent_id):
        raise ValueError("Invalid agent ID")

    KEY_DIR.mkdir(parents=True, exist_ok=True)

    private_path = KEY_DIR / f"{agent_id}_private.pem"
    public_path = KEY_DIR / f"{agent_id}_public.pem"

    if private_path.exists() or public_path.exists():
        raise FileExistsError(f"Keys already exist for {agent_id}")

    private_key, public_key = generate_keypair()

    with private_path.open("xb") as f:
        f.write(
            private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )

    with public_path.open("xb") as f:
        f.write(public_key_to_pem(public_key))

    return private_path, public_path