"""
Alice (Phase 2): generates the RSA key pair and sends the PUBLIC key to Bob.
Usage:  python3 alice.py            (Bob on this same computer)
        python3 alice.py 192.168.1.20   (Bob on another computer: use his IP or hostname)
"""

import sys

import rsa_core
from tcp_utils import send_line

BOB_HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
BOB_PORT = 5001


if __name__ == "__main__":
    print("Alice: generating 1024-bit RSA key pair...")
    keys = rsa_core.generate_keypair()
    n, e, d = keys["n"], keys["e"], keys["d"]      # d stays with Alice, always
    print(f"Alice: n ({n.bit_length()} bits) = {n}")
    print(f"Alice: e = {e}")

    input("Alice: press Enter to 'send' the public key to Bob... ")
    try:
        send_line(BOB_HOST, BOB_PORT, f"{n},{e}")  # only n and e leave this program
        print(f"Alice: public key sent to {BOB_HOST}:{BOB_PORT}")
    except (ConnectionRefusedError, TimeoutError, OSError) as err:
        print(f"Alice: could not reach Bob at {BOB_HOST}:{BOB_PORT} ({err}). "
              f"Start bob.py first.")
