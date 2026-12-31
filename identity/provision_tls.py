from datetime import datetime, timedelta, timezone
from ipaddress import ip_address

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

from identity.key_manager import KEY_DIR


TLS_DIR = KEY_DIR.parent / "tls"

CA_CERT = TLS_DIR / "ca_cert.pem"
SERVER_CERT = TLS_DIR / "safe_agent_cert.pem"
SERVER_KEY = TLS_DIR / "safe_agent_tls_private.pem"


def provision_tls():
    TLS_DIR.mkdir(parents=True, exist_ok=True)

    if any(p.exists() for p in (CA_CERT, SERVER_CERT, SERVER_KEY)):
        raise FileExistsError("TLS files already exist")

    now = datetime.now(timezone.utc)

    # Generate local CA
    ca_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    ca_name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "VAD Research CA")
    ])

    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(
            x509.BasicConstraints(ca=True, path_length=0),
            critical=True,
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=False,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )

    # Generate Safe Agent TLS key
    server_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    server_name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")
    ])

    # Issue Safe Agent certificate using local CA
    server_cert = (
        x509.CertificateBuilder()
        .subject_name(server_name)
        .issuer_name(ca_name)
        .public_key(server_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=30))
        .add_extension(
            x509.BasicConstraints(ca=False, path_length=None),
            critical=True,
        )
        .add_extension(
            x509.SubjectAlternativeName([
                x509.IPAddress(ip_address("127.0.0.1"))
            ]),
            critical=False,
        )
        .add_extension(
            x509.ExtendedKeyUsage([
                ExtendedKeyUsageOID.SERVER_AUTH
            ]),
            critical=False,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(
                server_key.public_key()
            ),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(
                ca_key.public_key()
            ),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )

    with CA_CERT.open("xb") as f:
        f.write(ca_cert.public_bytes(serialization.Encoding.PEM))

    with SERVER_CERT.open("xb") as f:
        f.write(server_cert.public_bytes(serialization.Encoding.PEM))

    with SERVER_KEY.open("xb") as f:
        f.write(server_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ))

    print(f"TLS certificates created: {TLS_DIR}")


if __name__ == "__main__":
    provision_tls()