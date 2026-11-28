"""
Makes a SELF-SIGNED certificate for trying HTTPS on your own computer.

  python3 make_cert.py            -> certs/dev.crt and certs/dev.key

Browsers show a warning for self-signed certificates, because no authority vouches
for them. For the hosted site, get a real certificate from Let's Encrypt
(see deploy/DEPLOY.md).
"""

import datetime
import ipaddress
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

out = Path(__file__).with_name("certs")
out.mkdir(exist_ok=True)

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
                  x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Card Vault (development)")])
now = datetime.datetime.now(datetime.timezone.utc)
cert = (x509.CertificateBuilder()
        .subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=1))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName([
            x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False)
        .sign(key, hashes.SHA256()))

(out / "dev.key").write_bytes(key.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
    serialization.NoEncryption()))
(out / "dev.crt").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
print(f"Wrote {out / 'dev.crt'} and {out / 'dev.key'} (valid 365 days)")
