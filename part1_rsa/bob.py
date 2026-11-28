"""
Bob (Phase 2): waits for Alice's public key.
Run this FIRST, then run alice.py.
"""

from tcp_utils import serve_forever

BOB_PORT = 5001          # Bob's door: Alice delivers the public key here

public_key = {}          # will hold Alice's (n, e) once it arrives


def on_public_key(line: str, addr) -> None:
    n_text, e_text = line.split(",")
    public_key["n"] = int(n_text)
    public_key["e"] = int(e_text)
    print(f"Bob: received a public key from {addr[0]}:{addr[1]}")
    print(f"Bob: n ({public_key['n'].bit_length()} bits) = {public_key['n']}")
    print(f"Bob: e = {public_key['e']}")


if __name__ == "__main__":
    print("Bob: waiting for Alice's public key...")
    serve_forever(BOB_PORT, on_public_key)
