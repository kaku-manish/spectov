"""Starts isolated FastAPI backend + Vite server, runs Phase 7 Playwright E2E suite, and cleans up."""

import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
VITE_CMD = ROOT / "frontend" / "node_modules" / ".bin" / "vite.cmd"
BACKEND_PORT = "18000"
FRONTEND_PORT = "15173"
BACKEND_URL = f"http://127.0.0.1:{BACKEND_PORT}"
FRONTEND_URL = f"http://127.0.0.1:{FRONTEND_PORT}"


def wait_for_http(url: str, timeout: float = 60.0) -> None:
    deadline = time.time() + timeout
    last_err = None
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    while time.time() < deadline:
        try:
            with opener.open(url, timeout=3) as resp:
                if resp.status < 500:
                    return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        time.sleep(0.5)
    raise RuntimeError(f"Timed out waiting for {url}: {last_err}")


def main() -> int:
    env = os.environ.copy()
    env["FRONTEND_URL"] = FRONTEND_URL
    env["VITE_API_BASE_URL"] = BACKEND_URL
    env["NO_PROXY"] = "127.0.0.1,localhost"
    env["no_proxy"] = "127.0.0.1,localhost"

    backend_log = open(ROOT / "frontend" / "phase7_e2e_backend.log", "w", encoding="utf-8")
    frontend_log = open(ROOT / "frontend" / "phase7_e2e_frontend.log", "w", encoding="utf-8")
    backend_proc = subprocess.Popen(
        [
            str(PYTHON),
            "-m",
            "uvicorn",
            "backend.main:create_app",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            BACKEND_PORT,
        ],
        cwd=str(ROOT),
        env=env,
        stdout=backend_log,
        stderr=subprocess.STDOUT,
        text=True,
    )
    frontend_proc = subprocess.Popen(
        [
            str(VITE_CMD),
            "--host",
            "127.0.0.1",
            "--port",
            FRONTEND_PORT,
            "--strictPort",
        ],
        cwd=str(ROOT / "frontend"),
        env=env,
        stdout=frontend_log,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        print(f"Waiting for FastAPI backend on {BACKEND_URL}/api/health ...")
        wait_for_http(f"{BACKEND_URL}/api/health", timeout=120.0)
        print(f"Waiting for Vite frontend on {FRONTEND_URL} ...")
        wait_for_http(FRONTEND_URL, timeout=30.0)
        print("Running frontend/tests/e2e/phase7_e2e.mjs ...")
        res = subprocess.run(
            ["node", "frontend/tests/e2e/phase7_e2e.mjs"],
            cwd=str(ROOT),
            env=env,
            check=False,
        )
        return res.returncode
    finally:
        for proc in (frontend_proc, backend_proc):
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        backend_log.close()
        frontend_log.close()
        b_txt = (ROOT / "frontend" / "phase7_e2e_backend.log").read_text(encoding="utf-8", errors="ignore")
        f_txt = (ROOT / "frontend" / "phase7_e2e_frontend.log").read_text(encoding="utf-8", errors="ignore")
        print("=== BACKEND LOG TAIL ===")
        print("\n".join(b_txt.splitlines()[-20:]))
        print("=== FRONTEND LOG TAIL ===")
        print("\n".join(f_txt.splitlines()[-20:]))


if __name__ == "__main__":
    raise SystemExit(main())
