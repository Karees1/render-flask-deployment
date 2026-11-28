"""
Part 1 self-tests. Run:  python3 test_part1.py
Checks the text-to-blocks logic (no windows, no network).
"""

import rsa_core
import rsa_text

keys = rsa_core.generate_keypair()
n, e, d = keys["n"], keys["e"], keys["d"]
size = rsa_text.block_size(n)
print(f"n is {n.bit_length()} bits, {size} message bytes per block")

samples = [
    "A",
    "Hello Bob",
    "café – über \U0001F512",           # accents, dash, emoji
    "x" * (size - 1), "x" * size, "x" * (size + 1),   # block boundaries
    "y" * (size * 2), "z" * (size * 3 + 5),
    "\x00\x00 leading control bytes survive",
]
failures = 0
for text in samples:
    cipher = rsa_text.encrypt_text(text, e, n)
    back = rsa_text.decrypt_text(cipher, d, n)
    blocks = cipher.count(",") + 1
    ok = back == text
    failures += not ok
    label = text[:24].replace("\x00", "\\0")
    print(f"{'PASS' if ok else 'FAIL'}  {len(text.encode()):4d} bytes -> {blocks} block(s)  {label!r}")

try:
    rsa_text.encrypt_text("", e, n)
    print("FAIL  empty message was accepted")
    failures += 1
except ValueError:
    print("PASS  empty message is rejected")

print("ALL PASS" if failures == 0 else f"{failures} FAILURE(S)")
raise SystemExit(1 if failures else 0)
