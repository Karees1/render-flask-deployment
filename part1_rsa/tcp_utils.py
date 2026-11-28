"""
TCP helpers shared by Alice and Bob (Phase 2).

Two functions, one for each side of a connection:
  send_line()     - the CLIENT side: knock on someone's door and hand over one line
  serve_forever() - the SERVER side: wait at a door and receive lines as they arrive

A "line" is just text ending in a newline. TCP is a stream of bytes with no
built-in message boundaries, so the newline is how the receiver knows a
message is complete.
"""

import socket


def send_line(host: str, port: int, line: str) -> None:
    """Open a connection to host:port, send one line, close the connection."""
    with socket.create_connection((host, port), timeout=10) as s:
        s.sendall((line + "\n").encode("utf-8"))


def serve_forever(port: int, handler, host: str = "0.0.0.0") -> None:
    """Listen on a port. For every connection that arrives, read one line and
    call handler(line, address). Runs until the program is stopped."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host, port))
        server.listen()
        print(f"[listening on {host}:{port}]")
        while True:
            conn, addr = server.accept()          # blocks until someone connects
            with conn, conn.makefile("r", encoding="utf-8") as f:
                line = f.readline().strip()       # reads up to the newline
            handler(line, addr)
