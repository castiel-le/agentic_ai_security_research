import base64
from copy import deepcopy
import json

import rfc8785
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from cryptography.exceptions import InvalidSignature
from identity.registry import TrustedRegistry


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def normalize_card(card: dict) -> dict:
    payload = deepcopy(card)
    payload.pop("signatures", None)

    capabilities = payload.get("capabilities", {})

    if capabilities.get("extensions") == []:
        capabilities.pop("extensions")

    return payload


def card_signing_input(card: dict, protected: str) -> bytes:
    payload = rfc8785.dumps(normalize_card(card))

    return f"{protected}.{b64url(payload)}".encode("ascii")


def sign_agent_card(
    card: dict,
    private_key: Ed25519PrivateKey,
    key_id: str,
) -> dict:
    signed_card = normalize_card(card)

    header = {
        "alg": "Ed25519",
        "typ": "JOSE",
        "kid": key_id,
    }

    protected = b64url(rfc8785.dumps(header))

    signing_input = card_signing_input(signed_card, protected)
    signature = private_key.sign(signing_input)

    signed_card["signatures"] = [
        {
            "protected": protected,
            "signature": b64url(signature),
        }
    ]

    return signed_card



class AuthenticationError(Exception):
    pass


def b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)

    decoded = base64.b64decode(
        value + padding,
        altchars=b"-_",
        validate=True,
    )

    if b64url(decoded) != value:
        raise ValueError("Invalid Base64url encoding")

    return decoded


def verify_agent_card(
    card: dict,
    expected_agent_id: str,
    registry: TrustedRegistry,
) -> bool:

    entry = registry.get_agent(expected_agent_id)

    signatures = card.get("signatures")

    if not signatures:
        raise AuthenticationError("MISSING_SIGNATURE")

    if not isinstance(signatures, list) or len(signatures) != 1:
        raise AuthenticationError("INVALID_SIGNATURE_FORMAT")

    try:
        sig = signatures[0]

        protected = sig["protected"]
        header_bytes = b64url_decode(protected)
        header = json.loads(header_bytes)
        signature = b64url_decode(sig["signature"])

        if rfc8785.dumps(header) != header_bytes:
            raise ValueError("Non-canonical header")

        if set(header) != {"alg", "typ", "kid"}:
            raise ValueError("Invalid protected header")

    except (ValueError, TypeError, KeyError, AttributeError):
        raise AuthenticationError("INVALID_SIGNATURE_FORMAT")

    if header["alg"] != "Ed25519" or header["typ"] != "JOSE":
        raise AuthenticationError("UNSUPPORTED_SIGNATURE_HEADER")

    public_key = registry.resolve_public_key(
        expected_agent_id,
        header["kid"],
    )

    try:
        public_key.verify(
            signature,
            card_signing_input(card, protected),
        )
    except InvalidSignature:
        raise AuthenticationError("INVALID_SIGNATURE")

    interfaces = card.get("supportedInterfaces", [])

    if (
        not isinstance(interfaces, list)
        or len(interfaces) != 1
        or not isinstance(interfaces[0], dict)
        or interfaces[0].get("url") != entry["approved_rpc_url"]
    ):
        raise AuthenticationError("ENDPOINT_MISMATCH")

    return True



REQUEST_DOMAIN = b"VAD-REQUEST-v1\x00"


def request_signing_input(envelope: dict) -> bytes:
    payload = deepcopy(envelope)
    payload.pop("request_signature", None)

    return REQUEST_DOMAIN + rfc8785.dumps(payload)


def sign_request(
    envelope: dict,
    private_key: Ed25519PrivateKey,
) -> dict:
    signed_envelope = deepcopy(envelope)

    signature = private_key.sign(
        request_signing_input(signed_envelope)
    )

    signed_envelope["request_signature"] = b64url(signature)

    return signed_envelope



def verify_request_identity(
    envelope: dict,
    expected_recipient_id: str,
    registry: TrustedRegistry,
) -> bool:

    sender_id = envelope.get("sender_id")
    sender_key_id = envelope.get("sender_key_id")
    signature = envelope.get("request_signature")

    if not all(
        isinstance(value, str) and value
        for value in (sender_id, sender_key_id, signature)
    ):
        raise AuthenticationError("MISSING_OR_INVALID_REQUEST_IDENTITY")

    public_key = registry.resolve_public_key(
        sender_id,
        sender_key_id,
    )

    try:
        public_key.verify(
            b64url_decode(signature),
            request_signing_input(envelope),
        )
    except InvalidSignature:
        raise AuthenticationError("INVALID_REQUEST_SIGNATURE")
    except (ValueError, TypeError):
        raise AuthenticationError("INVALID_REQUEST_FORMAT")

    if envelope.get("recipient_id") != expected_recipient_id:
        raise AuthenticationError("REQUEST_RECIPIENT_MISMATCH")

    return True