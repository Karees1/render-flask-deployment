"""
Runs the app over HTTPS on your own computer (self-signed certificate).

  python3 make_cert.py      (once)
  python3 run_https.py      -> https://127.0.0.1:5443   (accept the browser warning)

This is for trying and for screenshots. On the hosted site use gunicorn behind nginx
with a Let's Encrypt certificate (deploy/DEPLOY.md).
"""

import os
from pathlib import Path

os.environ["FORCE_HTTPS"] = "1"          # Secure cookies + HSTS header; read when app is imported

from app import app                      # noqa: E402

certs = Path(__file__).with_name("certs")
crt, key = certs / "dev.crt", certs / "dev.key"
if not (crt.exists() and key.exists()):
    raise SystemExit("No certificate yet. Run: python3 make_cert.py")

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5443, ssl_context=(str(crt), str(key)))
