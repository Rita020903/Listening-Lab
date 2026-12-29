"""Run the local Listening Lab server with the Python standard library."""

import argparse
from pathlib import Path
import sys


def main():
    if sys.version_info < (3, 10):
        sys.exit("Python 3.10 or newer is required.")
    parser = argparse.ArgumentParser(description="Listening Lab · local listening studio")
    parser.add_argument("--port", type=int, default=8791, help="Loopback port (default 8791)")
    parser.add_argument(
        "--data",
        type=Path,
        default=Path(__file__).resolve().parent / ".listening",
        help="Folder for listening.sqlite3 (default .listening next to run.py)",
    )
    parser.add_argument(
        "--empty", action="store_true", help="Skip loading examples. Existing records are kept."
    )
    opts = parser.parse_args()
    if not 0 <= opts.port <= 65535:
        parser.error("Port must be between 0 and 65535.")
    try:
        import sqlite3
    except ImportError:
        sys.exit("SQLite support is required. Install Python with the sqlite3 module.")
    from listening.server import Server

    try:
        server = Server(opts.port, opts.data, empty=opts.empty)
    except (OSError, sqlite3.Error) as exc:
        sys.exit(f"Unable to start ({exc}). Try --port 8792 or --data <writable folder>.")
    with server:
        print(
            f"Listening Lab · http://127.0.0.1:{server.server_port}/  ·  Ctrl+C to stop",
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
