"""
RSA core (Phase 1) - APT3090 Part 1.
Generates a 1024-bit RSA key pair and proves encrypt/decrypt works locally.
No networking yet; the socket phases will import this module.
"""

import secrets  # cryptographically secure randomness (Python's SecureRandom)
from math import gcd

PRIME_BITS = 512          # p and q are 512 bits each -> n is 1024 bits
CERTAINTY = 50            # error probability <= 1 / 2^50
E = 65537                 # public exponent (standard choice)

# Small primes used to throw out most composites cheaply before Miller-Rabin
_SMALL_PRIMES = [
    2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67,
    71, 73, 79, 83, 89, 97,
]


def is_probable_prime(n: int, certainty: int = CERTAINTY) -> bool:
    """Miller-Rabin test. Each round errs with prob <= 1/4, so
    `certainty` bits of confidence needs ceil(certainty / 2) rounds."""
    if n < 2:
        return False
    for sp in _SMALL_PRIMES:
        if n == sp:
            return True
        if n % sp == 0:
            return False

    # write n - 1 as 2^r * d with d odd
    r, d = 0, n - 1
    while d % 2 == 0:
        d //= 2
        r += 1

    rounds = (certainty + 1) // 2          # 25 rounds -> error <= 4^-25 = 2^-50
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2   # random witness in [2, n-2]
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False                   # a proves n is composite
    return True


def generate_prime(bits: int = PRIME_BITS) -> int:
    """Random prime of exactly `bits` bits using the secure RNG."""
    while True:
        candidate = secrets.randbits(bits)
        # force the top TWO bits so p*q is always a full 1024-bit number,
        # and the lowest bit so the candidate is odd
        candidate |= (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        if is_probable_prime(candidate):
            return candidate


def generate_keypair():
    """Return ((n, e), (n, d)) plus the internals for the report."""
    while True:
        p = generate_prime()
        q = generate_prime()
        if p == q:
            continue
        n = p * q
        phi = (p - 1) * (q - 1)
        if gcd(E, phi) != 1:               # e must be coprime with phi
            continue
        d = pow(E, -1, phi)                # modular inverse: e*d = 1 (mod phi)
        return {"p": p, "q": q, "n": n, "phi": phi, "e": E, "d": d}


def encrypt(m: int, e: int, n: int) -> int:
    """C = M^e mod n"""
    if not 0 <= m < n:
        raise ValueError("message integer must be in [0, n)")
    return pow(m, e, n)


def decrypt(c: int, d: int, n: int) -> int:
    """M = C^d mod n"""
    return pow(c, d, n)


if __name__ == "__main__":
    k = generate_keypair()
    print(f"p ({k['p'].bit_length()} bits) = {k['p']}\n")
    print(f"q ({k['q'].bit_length()} bits) = {k['q']}\n")
    print(f"n ({k['n'].bit_length()} bits) = {k['n']}\n")
    print(f"phi = {k['phi']}\n")
    print(f"e = {k['e']}\n")
    print(f"d = {k['d']}\n")

    m = 123456789
    c = encrypt(m, k["e"], k["n"])
    back = decrypt(c, k["d"], k["n"])
    print(f"M         = {m}")
    print(f"C = M^e   = {c}")
    print(f"M = C^d   = {back}")
    print("ROUND TRIP OK" if back == m else "ROUND TRIP FAILED")
