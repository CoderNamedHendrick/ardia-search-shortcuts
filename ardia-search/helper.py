"""Offline sandboxed page bridge. All browser mutations live in companion.py."""
import collections
import json
import os
import socket
import time
import uuid
from pathlib import Path


class Bridge:
    def __init__(self, send, wake=None):
        self.send = send
        self.seq = 0
        self.views = set()
        self.queue = collections.OrderedDict()
        self.engines = []
        self.heartbeat = 0
        self.error = None
        self.wake = wake

    def request(self, method, params):
        self.seq += 1
        self.send({"id": self.seq, "method": method, "params": params})

    def state(self):
        return {"type": "state", "connected": time.monotonic() - self.heartbeat < 8,
                "engines": self.engines, "pending": len(self.queue), "error": self.error}

    def post(self, message, view=None):
        self.request("page.post", {"message": message, **({"view": view} if view else {})})

    def handle(self, message):
        if "pageMessage" in message:
            data = message["pageMessage"]
            if not isinstance(data, dict):
                return
            view = message.get("view")
            if data.get("action") == "refresh":
                if self.wake:
                    try:
                        self.wake()
                    except OSError:
                        self.error = "Could not signal the automatic companion launcher."
                self.post(self.state(), view)
                return
            if data.get("action") not in ("add", "edit", "remove", "scan", "import-arc"):
                return
            if not self.state()["connected"]:
                self.post({"type": "result", "ok": False, "error": "Shortcut management is connecting. Please try again in a moment."}, view)
            elif len(self.queue) >= 16:
                self.post({"type": "result", "ok": False, "error": "Too many pending changes. Wait and try again."}, view)
            else:
                if not isinstance(data.get('data', {}), dict):
                    self.post({'type': 'result', 'ok': False, 'error': 'Invalid search details.'}, view)
                    return
                if data['action'] in ('edit', 'remove') and not isinstance(data.get('data', {}).get('id'), str):
                    self.post({'type': 'result', 'ok': False, 'error': 'Search ID must be a string.'}, view)
                    return
                operation = {"id": str(uuid.uuid4()), "action": data["action"], "data": data.get("data", {})}
                self.queue[operation["id"]] = operation
                self.post({"type": "queued", "id": operation["id"]}, view)
        elif "call" in message and "tool" in message:
            try:
                if message.get("caller", {}).get("kind") != "cli":
                    raise ValueError("Only the local control companion may call these tools.")
                data = message.get("input") or {}
                tool = message["tool"]
                if tool == "poll":
                    self.heartbeat = time.monotonic()
                    self.engines = data.get("engines", [])
                    self.error = data.get("error")
                    self.post(self.state())
                    result = {"operation": next(iter(self.queue.values()), None)}
                elif tool == "complete":
                    op_id = data.get("id")
                    if op_id not in self.queue:
                        raise ValueError("No matching pending operation.")
                    del self.queue[op_id]
                    self.post({"type": "result", **data})
                    result = {"ok": True}
                elif tool == "diagnostics":
                    result = {**self.state(), "operations": list(self.queue.values())}
                else:
                    raise ValueError("Unknown tool.")
                self.request("result", {"call": message["call"], "result": result})
            except (ValueError, TypeError) as exc:
                self.request("result", {"call": message["call"], "error": str(exc)})


def main():
    channel = socket.socket(fileno=3)
    stream = channel.makefile("rwb", buffering=0)

    def send(value):
        stream.write(json.dumps(value, separators=(",", ":")).encode() + b"\n")

    signal = Path.home() / 'companion-wake'
    marker = Path.home() / 'auto-launch.json'
    def wake():
        if marker.exists():
            os.utime(signal, follow_symlinks=False)
    bridge = Bridge(send, wake)
    bridge.request("hello", {})
    for line in stream:
        try:
            bridge.handle(json.loads(line))
        except (ValueError, TypeError, KeyError):
            continue


if __name__ == "__main__":
    main()
