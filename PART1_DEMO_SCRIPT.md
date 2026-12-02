# Part 1 demo script — RSA over TCP (for the Google Vids recording)

Target length: 6–9 minutes. Every member should be visible or heard presenting a part, per the lecturer's instructions, so speaking parts below are split across all five roles. Adjust names to who's actually available on recording day — what matters is that every voice is on the video somewhere.

## Before you hit record

- Both laptops on the same Wi-Fi network. Run `ipconfig` (Windows) or `ifconfig`/`ip a` (Mac/Linux) on each to get their current IPs — they change between networks, so don't reuse the ones in the written report.
- Windows Firewall: allow Python through it on whichever laptop is running Windows, or the incoming connection will silently fail.
- Decide who is Alice and who is Bob *before* recording. Bob starts first (`python3 bob_gui.py`), since Alice connects to Bob's address.
- Close anything on-screen you don't want visible (other chats, bookmarks bar, notifications).
- Do one silent dry run first — this whole script, without recording — so nobody is reading it live. That's the actual "practice" pass.

## Cast (suggested — swap freely)

| Who | Says what |
| --- | --- |
| Role 5 | Opens and closes the video: states group number, course code, and reads out everyone's name and ID. |
| Role 1 (Ian) | Narrates key generation: the math, and the three things you must be able to explain out loud. |
| Role 2 | Narrates Alice sending the public key, and later receiving + decrypting the ciphertext. |
| Role 3 | Narrates Bob receiving the key, encrypting, and sending the ciphertext. |
| Role 4 | Runs the two laptops, confirms the two-computer setup on camera. |

## Shot-by-shot

**1. Intro (Role 5, ~20s).** On camera or voiceover: *"This is Group 7's demo for APT3090 Part 1, RSA over TCP. Group members: [read all five names and ID numbers]. We'll show key generation, the public key crossing the network to Bob, Bob encrypting a message, and Alice decrypting it, on two separate computers."*

**2. Two-computer setup (Role 4, ~30s).** Show both laptops side by side (two windows, or picture-in-picture, or just cut between two screen recordings — Google Vids can combine clips). Say which machine is Alice, which is Bob, and run `ipconfig`/`ifconfig` on screen so the IPs are visible. Start `bob_gui.py` first — point out the `[listening on 0.0.0.0:5001]` line.

**3. Key generation (Role 1 / Ian, ~90s — this is the part you own, make it count).** Start `alice_gui.py <bob's IP>`. Click **"1. Generate keys"**. While it runs, say:

> "Alice is generating two 512-bit prime numbers, p and q, using Python's `secrets` module — a cryptographically secure random source, same idea as Java's SecureRandom. Each candidate is tested with the Miller-Rabin primality test at certainty 50, which is 25 rounds: each round either proves a number composite, or in the worst case is wrong with probability at most 1 in 4, so 25 independent rounds push the error down to at most 1 in 2^50. Once we have p and q, n is their product — always 1024 bits — and phi is (p-1)(q-1). e is fixed at 65537, and d is the modular inverse of e mod phi."

Then, pointing at the screen once the values appear: *"p and q have to be different primes — if they were equal, n would just be p squared, and anyone could recover p by taking a square root. And phi has to stay secret, because anyone who has phi can compute d directly from e — the only thing actually protecting d is that phi is never sent anywhere."* This is the exact explanation the brief's Definition of Done asks you to give out loud, so say it close to this, not word-for-word memorized.

**4. Sending the public key (Role 2, ~30s).** Click **"Send public key to Bob"**. Switch to Bob's screen: *"Bob just received Alice's public key, n and e — notice d never left Alice's machine, only the public half crossed the network."* Point at Bob's log line showing `n (1024 bits) = ...` and `e = 65537`.

**5. Bob encrypts (Role 3, ~40s).** On Bob's screen, type a short plaintext (e.g. "Hello Alice, this is Bob."), click **Send**. Say: *"Bob converts the message to a number and computes the ciphertext as C = M^e mod n using Alice's public key — he never needed Alice's private key to do this."* Point at the ciphertext logged on screen before it's sent.

**6. Alice decrypts (Role 2, ~30s).** Switch back to Alice's screen, showing the ciphertext arriving and the decrypted text appearing. *"Alice decrypts with M = C^d mod n, using her private exponent d, which only ever existed on her machine. The decrypted text matches exactly what Bob typed."*

**7. Quick source-code walkthrough (Role 1 or whoever's comfortable, ~60–90s).** Don't read code line by line — open `rsa_core.py` and `alice_gui.py`/`bob_gui.py` side by side for a few seconds each and point at the specific functions: `generate_keypair()` for step 3, `encrypt()`/`decrypt()` for C = M^e mod n and M = C^d mod n, and `tcp_utils.py`'s `serve_forever`/`send_line` for the socket plumbing. This satisfies "a brief walk-through of the key parts of your source code" without turning into a reading of the file.

**8. Close (Role 5, ~15s).** *"That's RSA over TCP end to end, on two separate computers, with the private key never leaving Alice's machine. Thanks for watching."*

## Checklist against what's actually being graded

- [ ] RSA key generation shown (1024-bit key, 512-bit p and q via a secure random source) — step 3
- [ ] n and (p-1)(q-1), public key (n, e) and private key d shown — step 3
- [ ] Alice sends the public key to Bob over TCP — step 4
- [ ] Bob encrypts with C = M^e mod n and sends the ciphertext — step 5
- [ ] Alice decrypts with M = C^d mod n — step 6
- [ ] Brief source-code walkthrough — step 7
- [ ] Every group member visible or heard — spread across steps 1–8 above
- [ ] Group number, names and ID numbers stated — step 1

## After recording

- Export/share from Google Vids, click **Share**, add `smgithinji@usiu.ac.ke` as **Editor** (not Viewer — the instructions are explicit that viewer-only links are rejected).
- Ask a classmate outside the group to open the link and confirm it actually plays, before submission day.
- Paste the link into the submission description, clearly labelled: `Part 1 – RSA over TCP demo: [link]`.
