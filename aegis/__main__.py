import argparse
import sys

from .detection import train
from .gateway import Call, Gateway
from .llm import Ollama


def main():
    parser = argparse.ArgumentParser(description="AEGIS • local agent gateway")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="Launch the operator console and API")
    serve.add_argument("--audit-db", metavar="PATH", help="Keep the latest 500 redacted audit events in SQLite")
    serve.add_argument("--model", help="Locally installed Ollama model identifier")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--no-browser", action="store_true")
    mcp = sub.add_parser("mcp", help="Run the stdio bridge")
    mcp.add_argument("--port", type=int, default=8765)
    sub.add_parser("demo", help="Run synthetic examples in this process")
    args = parser.parse_args()
    if args.command == "mcp":
        from .mcp_server import run
        run(args.port)
        return
    train()
    if args.command == "demo":
        gateway = Gateway()
        for tool, text, to in [
            ("kb.search", "refund", ""),
            ("mail.send", "Please review the refund.", "team@example.test"),
            ("records.export", "All orders", ""),
        ]:
            result = gateway.submit("support", Call(task="Check refund status", tool=tool, text=text, to=to))
            print(tool, "->", result["status"], result["reasons"], result["output"] or "")
            if result["status"] == "pending":
                print("  operator ->", gateway.resolve(result["id"], True)["status"])
        return
    import socket
    import threading
    import webbrowser
    import uvicorn
    from .server import create_app, keys
    credentials = keys()
    sock = socket.socket()
    sock.bind(("127.0.0.1", args.port))
    gateway = Gateway(Ollama(args.model) if args.model else None, audit_db=args.audit_db)
    app = create_app(gateway, credentials)
    url = f"http://127.0.0.1:{sock.getsockname()[1]}/#token=" + credentials["operator"]
    print("Private operator link (keep local, do not share):", url, file=sys.stderr)
    print("Reader token:", credentials["reader"], file=sys.stderr)
    print("Support token:", credentials["support"], file=sys.stderr)
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, args=[url]).start()
    from contextlib import closing
    with sock, closing(gateway):
        config = uvicorn.Config(app, access_log=False, log_level="warning", ws="none")
        uvicorn.Server(config).run(sockets=[sock])


if __name__ == "__main__":
    main()
