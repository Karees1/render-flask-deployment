"""
Text <-> RSA blocks (Phase 3).

RSA only encrypts integers smaller than n. A 1024-bit n holds at most 127 bytes,
so a sentence has to be cut into blocks, each block turned into an integer,
and each integer encrypted on its own.

A marker byte (0x01) is put in front of every block before it becomes an
integer. Without it, a block that starts with a zero byte would lose that byte
when converted to an integer and back. With it, 126 message bytes fit per block.

This is "textbook RSA": no padding, so the same plaintext always gives the same
ciphertext. That is fine for this assignment; real systems use OAEP padding.
"""

from rsa_core import decrypt, encrypt


def block_size(n: int) -> int:
    """Message bytes per block (one byte of the integer is the 0x01 marker)."""
    return (n.bit_length() - 1) // 8 - 1


def text_to_blocks(text: str, n: int) -> list[int]:
    data = text.encode("utf-8")
    size = block_size(n)
    return [
        int.from_bytes(b"\x01" + data[i:i + size], "big")
        for i in range(0, len(data), size)
    ]


def blocks_to_text(blocks: list[int]) -> str:
    data = b""
    for m in blocks:
        raw = m.to_bytes((m.bit_length() + 7) // 8, "big")
        data += raw[1:]                      # drop the 0x01 marker
    return data.decode("utf-8")


def encrypt_text(text: str, e: int, n: int) -> str:
    """Return the ciphertext as one line: block ciphertexts joined by commas."""
    if not text:
        raise ValueError("nothing to encrypt")
    return ",".join(str(encrypt(m, e, n)) for m in text_to_blocks(text, n))


def decrypt_text(line: str, d: int, n: int) -> str:
    """Reverse of encrypt_text."""
    blocks = [decrypt(int(c), d, n) for c in line.split(",")]
    return blocks_to_text(blocks)
