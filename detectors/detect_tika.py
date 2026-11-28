#!/usr/bin/env python3
"""Detector adapter: Apache Tika (Java ecosystem).

Starts one tika-server for the whole batch and asks it to detect each file over
HTTP (PUT /detect/stream), so the JVM starts once rather than per file. Falls
back to per-file `tika-app --detect` if the server jar isn't present.
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

TOOL = "tika"
SERVER_JAR = os.environ.get("TIKA_SERVER_JAR", "/opt/tika/tika-server.jar")
APP_JAR = os.environ.get("TIKA_JAR", "/opt/tika/tika-app.jar")
PORT = 9998
BASE = f"http://127.0.0.1:{PORT}"


def start_server() -> subprocess.Popen | None:
    if not os.path.exists(SERVER_JAR):
        return None
    proc = subprocess.Popen(
        ["java", "-jar", SERVER_JAR, "--port", str(PORT), "--host", "127.0.0.1"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(120):  # up to ~60s for the JVM to come up
        try:
            with urllib.request.urlopen(f"{BASE}/version", timeout=1) as r:
                if r.status == 200:
                    return proc
        except Exception:
            time.sleep(0.5)
    proc.terminate()
    return None


def detect_via_server(path: str) -> dict:
    try:
        with open(path, "rb") as f:
            req = urllib.request.Request(
                f"{BASE}/detect/stream", data=f.read(), method="PUT",
                headers={"Accept": "text/plain"},
            )
        with urllib.request.urlopen(req, timeout=60) as r:
            mime = r.read().decode("utf-8", "replace").strip()
        return {"path": path, "tool": TOOL, "mime": mime or None, "raw": mime}
    except Exception as e:
        return {"path": path, "tool": TOOL, "mime": None, "raw": None, "error": str(e)[:200]}


def detect_via_app(path: str) -> dict:
    try:
        out = subprocess.run(["java", "-jar", APP_JAR, "--detect", path],
                             capture_output=True, text=True, check=True).stdout.strip()
        return {"path": path, "tool": TOOL, "mime": out or None, "raw": out}
    except subprocess.CalledProcessError as e:
        return {"path": path, "tool": TOOL, "mime": None, "raw": None, "error": e.stderr.strip()[:200]}


def main(paths: list[str]) -> int:
    server = start_server()
    detect = detect_via_server if server else detect_via_app
    try:
        for p in paths:
            print(json.dumps(detect(p), ensure_ascii=False), flush=True)
    finally:
        if server:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
