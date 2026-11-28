"""
End-to-end GUI test: runs the real Alice and Bob windows and clicks their
buttons from code. Needs a display (on a headless server: xvfb-run).

  terminal 1:  python3 test_gui_driver.py bob
  terminal 2:  python3 test_gui_driver.py alice
"""

import sys
import time
import tkinter as tk

from alice_gui import AliceApp
from bob_gui import BobApp

MESSAGE = ("Hello Alice \U0001F512 – this message is long enough to need several "
           "RSA blocks, because one block only holds 126 bytes. ") * 3


def pump(root, seconds, condition):
    """Keep the window alive (processing events) until condition() or timeout."""
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def run_bob():
    root = tk.Tk()
    app = BobApp(root)
    if not pump(root, 90, lambda: app.public_key is not None):
        print("BOB FAIL: never received Alice's public key"); return 1
    app.msg_var.set(MESSAGE)
    app.send_btn.invoke()                              # click "Send"
    if not pump(root, 15, lambda: app.sent_ok == 1):
        print("BOB FAIL: ciphertext was not delivered"); return 1
    print(f"BOB PASS: got a {app.public_key[0].bit_length()}-bit public key, delivered the ciphertext")
    return 0


def run_alice():
    root = tk.Tk()
    app = AliceApp(root)
    app.gen_btn.invoke()                               # click "Generate keys"
    if not pump(root, 60, lambda: app.keys is not None):
        print("ALICE FAIL: key generation timed out"); return 1
    app.send_btn.invoke()                              # click "Send public key"
    if not pump(root, 90, lambda: len(app.received) == 1):
        print("ALICE FAIL: never received a ciphertext"); return 1
    ok = app.received[0] == MESSAGE
    print("ALICE PASS: decrypted text equals what Bob typed" if ok
          else "ALICE FAIL: decrypted text differs")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(run_bob() if sys.argv[1] == "bob" else run_alice())
