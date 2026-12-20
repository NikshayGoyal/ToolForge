"""CPU-only release checks. Does not install Docker, publish files or load weights."""
import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def cmd(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True, timeout=60).strip()


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def probe(url, live=False):
    def request(route, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url + route, data, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=240 if live else 5) as response:
            return json.load(response)

    info = request("/health")
    require(info["status"] == "ready" and info["model"] is live, "Incorrect server mode")
    require(len(request("/catalog")["tools"]) == 2, "Unexpected tool catalog")
    for oid, expected in [("A-17", "in transit"), ("B-22", None)]:
        call = {"action": "call", "tool": "order_status", "arguments": {"order_id": oid}}
        result = request("/validate", {"query": "Where is A-17?", "text": json.dumps(call)})
        require(result["lookup"] == expected, "Wrong validation outcome")
    if live:
        result = request("/predict", {"query": "When was B-22 delivered?"})
        require(result.get("lookup") == "2026-02-08", "Unexpected live result: " + str(result))
    print("PASS", "live model" if live else "validator", "HTTP checks")


def container():
    if not shutil.which("docker"):
        print("PENDING: Docker CLI unavailable. Start Docker Desktop or use GitHub Actions.")
        return False
    try:
        platform = cmd("docker", "info", "--format", "{{.OSType}}")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        print("PENDING: Docker engine unavailable. Start Docker Desktop and retry.")
        return False
    if platform != "linux":
        print("PENDING: switch Docker Desktop to Linux containers.")
        return False
    subprocess.run(["docker", "build", "-t", "toolforge:release-check", "."], cwd=ROOT, check=True)
    cid = cmd("docker", "run", "-d", "-p", "127.0.0.1::8000", "toolforge:release-check")
    try:
        port = int(cmd("docker", "port", cid, "8000/tcp").rsplit(":", 1)[1])
        for _ in range(60):
            state = cmd("docker", "inspect", "--format", "{{.State.Health.Status}}", cid)
            if state == "healthy":
                break
            time.sleep(1)
        require(state == "healthy", "Container failed health check")
        probe(f"http://127.0.0.1:{port}")
        print("PASS Docker build and service")
    finally:
        subprocess.run(["docker", "rm", "-f", cid], check=True)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-port", type=int)
    parser.add_argument("--require-docker", action="store_true")
    args = parser.parse_args()
    subprocess.run([sys.executable, "-m", "toolforge.check_results"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], cwd=ROOT, check=True)
    if args.live_port:
        probe(f"http://127.0.0.1:{args.live_port}", live=True)
    if not container() and args.require_docker:
        sys.exit(1)
