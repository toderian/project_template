"""Private helper for run.sh. Prints only model, mode, tool names and counts."""

import argparse
import fcntl
import http.server
import json
import os
import pty
import select
import socket
import struct
import subprocess
import termios
import threading
import time
from pathlib import Path


FEATURES_OFF = """
shell_tool unified_exec view_image apps plugins multi_agent multi_agent_v2 goals
image_generation sleep_tool recommended_plugins tool_suggest code_mode code_mode_only
context_management current_time_reminder deferred_executor memories request_permissions_tool
standalone_web_search token_budget skill_search incremental_tools incremental_tools_legacy
incremental_tools_legacy_gcp default_mode_request_user_input
""".split()


def verify_isolation():
    allowed_root = {"usr", "lib", "lib64", "bin", "codex", "probe.py", "tmp",
                    "fake-home", "workspace", "proc", "dev"}
    allowed_env = {"PATH", "PWD", "HOME", "CODEX_HOME", "LC_CTYPE", "FAKE_CODEX_KEY", "TERM"}
    if (socket.if_nameindex() != [(1, "lo")]
            or len(Path("/proc/net/route").read_text().splitlines()) != 1
            or set(os.listdir("/")) != allowed_root
            or not set(os.environ) <= allowed_env
            or os.listdir("/workspace") or os.listdir("/fake-home")):
        raise SystemExit("Required isolation absent")
    Path("/fake-home/codex").mkdir()
    version = subprocess.check_output(["/codex", "--version"], text=True).strip()
    if version != "codex-cli 0.173.0":
        raise SystemExit("Version mismatch")


def write_profile(args, port):
    config = f"""
model = "{args.model}"
model_provider = "fixture"
approval_policy = "never"
sandbox_mode = "read-only"
web_search = "disabled"
check_for_update_on_startup = false
[history]
persistence = "none"
[projects."/workspace"]
trust_level = "trusted"
[model_providers.fixture]
name = "Synthetic offline fixture"
base_url = "http://127.0.0.1:{port}/v1"
wire_api = "responses"
env_key = "FAKE_CODEX_KEY"
request_max_retries = 0
stream_max_retries = 0
supports_websockets = false
"""
    if args.profile != "control":
        config += "\n[features]\n" + "".join(f"{key} = false\n" for key in FEATURES_OFF)
        config += """
[tools.update_plan]
enabled = false
[tools.experimental_request_user_input]
enabled = false
"""
    if args.profile == "restricted":
        config += """
[mcp_servers.codex_tui]
enabled = false
command = "/usr/bin/false"
"""
    codex_dir = Path("/fake-home/codex")
    (codex_dir / "config.toml").write_text(config)


def tool_names(tools, prefix=""):
    result = []
    for tool in tools:
        name = prefix + (tool.get("name") or tool["type"])
        result.append(name)
        for key in ("tools", "functions"):
            if key in tool:
                result.extend(tool_names(tool[key], name + "."))
    return result


def inventory(payload, expected_model):
    if payload.get("model") != expected_model:
        raise ValueError("model mismatch")
    arrays = []
    if "tools" in payload:
        arrays.append(("tools", payload["tools"]))
    for item in payload["input"]:
        if item["type"] == "additional_tools":
            arrays.append(("input.additional_tools", item["tools"]))
        elif item["type"] != "message":
            raise ValueError("unknown input shape")
    if len(arrays) != 1 or not isinstance(arrays[0][1], list):
        raise ValueError("unknown tools shape")
    location, tools = arrays[0]
    return {"location": location, "count": len(tools), "names": tool_names(tools)}


class Capture(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def stop_request(self):
        data = b'{"error":{"message":"fixture stopped request","type":"fixture"}}'
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = stop_request

    def do_POST(self):
        if self.path.rstrip("/").endswith("/responses"):
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size < 8 * 1024 * 1024:
                    raise ValueError("unexpected body size")
                result = inventory(json.loads(self.rfile.read(size)), self.server.model)
            except (ValueError, KeyError, TypeError):
                result = {"error": "unrecognized request"}
            self.server.captures.append(result)
            try:
                self.stop_request()
            finally:
                self.server.captured.set()
        else:
            self.stop_request()


def run_stdio(captured):
    proc = subprocess.Popen(
        ["/codex", "--strict-config", "app-server", "--stdio"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
    )

    def rpc(request_id, method, params):
        request = {"method": method, "params": params, "id": request_id}
        proc.stdin.write(json.dumps(request) + "\n")
        proc.stdin.flush()
        for line in proc.stdout:
            response = json.loads(line)
            if response.get("id") == request_id:
                return response["result"]
        raise RuntimeError(f"No response to {method}")

    try:
        rpc(1, "initialize", {"clientInfo": {"name": "synthetic_probe", "version": "1"},
                              "capabilities": {"experimentalApi": True}})
        proc.stdin.write('{"method":"initialized"}\n')
        proc.stdin.flush()
        thread = rpc(2, "thread/start", {
            "cwd": "/workspace", "ephemeral": True, "environments": [], "dynamicTools": [],
            "runtimeWorkspaceRoots": [], "selectedCapabilityRoots": [], "baseInstructions": "Fixture.",
        })
        rpc(3, "turn/start", {"threadId": thread["thread"]["id"], "environments": [],
                              "runtimeWorkspaceRoots": [], "input": [{"type": "text", "text": "probe"}]})
        captured.wait(10)
    finally:
        proc.terminate()
        proc.wait(timeout=3)


def run_tui(captured):
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 48, 120, 0, 0))

    def acquire_terminal():
        os.setsid()
        fcntl.ioctl(slave, termios.TIOCSCTTY, 0)

    proc = subprocess.Popen(
        ["/codex", "--strict-config", "--no-daemon", "--no-alt-screen", "probe"],
        stdin=slave, stdout=slave, stderr=slave, env=dict(os.environ, TERM="xterm-256color"),
        preexec_fn=acquire_terminal,
    )
    os.close(slave)
    queries = {b"\x1b[6n": b"\x1b[1;1R", b"\x1b[c": b"\x1b[?1;2c",
               b"\x1b[?u": b"\x1b[?0u", b"\x1b[>c": b"\x1b[>0;1;0c"}
    deadline = time.monotonic() + 16
    try:
        while not captured.is_set() and proc.poll() is None and time.monotonic() < deadline:
            if select.select([master], [], [], 0.1)[0]:
                try:
                    output = os.read(master, 65536)
                except OSError:
                    break
                for query, answer in queries.items():
                    if query in output:
                        os.write(master, answer)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=3)
        os.close(master)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frontend", choices=("exec", "stdio", "tui"))
    parser.add_argument("profile", choices=("restricted", "control", "with-tui-mcp"))
    parser.add_argument("model", choices=("gpt-5.3-codex", "gpt-6.2-sol"))
    args = parser.parse_args()
    verify_isolation()
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Capture) as server:
        server.captures = []
        server.captured = threading.Event()
        server.model = args.model
        write_profile(args, server.server_port)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        if args.frontend == "exec":
            subprocess.run(
                ["/codex", "--strict-config", "exec", "--ephemeral", "--ignore-rules",
                 "--skip-git-repo-check", "--json", "probe"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=16,
            )
        elif args.frontend == "stdio":
            run_stdio(server.captured)
        else:
            run_tui(server.captured)
        server.shutdown()
        captures = server.captures
    print(json.dumps({**vars(args), "captures": captures}))
    if len(captures) != 1 or "error" in captures[0]:
        return 2
    count = captures[0]["count"]
    if args.profile == "control":
        return 0 if count > 0 else 2
    return 0 if count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
