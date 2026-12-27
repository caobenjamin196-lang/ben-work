"""Self-contained MCP stdio sandbox, no cloud credentials or persistent health data."""
import datetime as dt
import hashlib
import os
import secrets
import socket
import tempfile
import threading
import time

import uvicorn
from agent_api import Demo, make_app
from agent_mcp import mcp

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        token = secrets.token_urlsafe(32)
        os.environ["DIARY_TOKEN"] = token
        os.environ["DIARY_PORT"] = str(sock.getsockname()[1])
        grant = dict(uid="sandbox", agent="openclaw-demo",
                     scopes=["preview", "summary:read", "meals:write", "exercise:write",
                             "entries:edit", "entries:undo"],
                     expires=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=12)).isoformat())
        app = make_app(Demo(tmp+"/demo.db"), {hashlib.sha256(token.encode()).hexdigest():grant})
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.025)
            else:
                raise RuntimeError("Sandbox API did not start")
            mcp.run(transport="stdio")
        finally:
            server.should_exit = True
            thread.join(5)
