"""Run the Growth Center UI in headless Edge with isolated state and live Groq."""
from __future__ import annotations
import os, shutil, socket, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

def main():
    if not EDGE.exists():
        raise FileNotFoundError(f"Headless Edge not found: {EDGE}")
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Set GROQ_API_KEY in the environment before running the live Groq UI test.")
    env = os.environ.copy()
    env["GROQ_API_KEY"] = api_key
    env["GROQ_MODELS"] = "openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b"
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = str(probe.getsockname()[1])
    sandbox = Path(tempfile.mkdtemp(prefix="growth-center-e2e-"))
    env["FIELDNOTE_E2E_DATA_DIR"] = str(sandbox / "data")
    env["FIELDNOTE_PORT"] = port
    server = subprocess.Popen([sys.executable, str(ROOT / "serve.py")], cwd=ROOT, env=env,
                              creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    result = None
    try:
        with tempfile.TemporaryDirectory(prefix="growth-center-edge-", ignore_cleanup_errors=True) as profile:
            args = [str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                    "--remote-debugging-port=9229", "--remote-allow-origins=*",
                    f"--user-data-dir={Path(profile) / 'profile'}", f"http://127.0.0.1:{port}"]
            browser = subprocess.Popen(args, creationflags=subprocess.CREATE_NO_WINDOW,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                import time
                time.sleep(2)
                node_env = os.environ.copy()
                node_env["FIELDNOTE_E2E_PORT"] = port
                result = subprocess.run(["node", str(ROOT / "analysis" / "browser_e2e.cjs")],
                                        cwd=ROOT, env=node_env, check=False)
            finally:
                subprocess.run(["taskkill", "/PID", str(browser.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                try:
                    browser.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    browser.kill()
        if result.returncode:
            raise RuntimeError(f"Headless UI test failed ({result.returncode}); isolated data retained at {sandbox}")
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
        if result is not None and result.returncode == 0:
            shutil.rmtree(sandbox, ignore_errors=True)

if __name__ == "__main__":
    main()
