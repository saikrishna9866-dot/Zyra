"""Personal Windows launcher for the existing ZYRA desktop project."""
import ctypes
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import build_opener, ProxyHandler


def serve(root, python, script):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen([
        str(python), "-m", "streamlit", "run", str(script),
        "--server.address=127.0.0.1", f"--server.port={port}",
        "--server.headless=true", "--server.fileWatcherType=none",
        "--browser.gatherUsageStats=false", "--theme.base=dark",
    ], cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
       stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        http = build_opener(ProxyHandler({}))
        end = time.monotonic() + 45
        while time.monotonic() < end:
            if proc.poll() is not None:
                raise RuntimeError("Streamlit stopped during startup. Check the original inbox still runs in your project environment.")
            try:
                with http.open(url + "/_stcore/health", timeout=1) as response:
                    if response.read(20).strip() == b"ok" and proc.poll() is None:
                        return proc, url
            except OSError:
                pass
            time.sleep(0.2)
        raise RuntimeError("ZYRA did not start in 45 seconds. Check your local Python environment and retry.")
    except BaseException:
        stop(proc)
        raise


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def main():
    root = Path(__file__).resolve().parent
    script = root / "zyra_inbox" / "zyra4_security.py"
    python = root / ".venv" / "Scripts" / "python.exe"
    if not script.is_file() or not python.is_file():
        raise RuntimeError("Place Start-ZYRA.pyw inside your original Zyra folder beside .venv and zyra_inbox. It needs .venv\\Scripts\\python.exe and zyra_inbox\\zyra4_security.py.")
    candidates = [Path(os.environ[k]) / "Microsoft/Edge/Application/msedge.exe"
                  for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") if k in os.environ]
    edge = next((p for p in candidates if p.is_file()), None)
    if not edge:
        raise RuntimeError("Microsoft Edge is required for this Windows app window.")
    proc, url = serve(root, python, script)
    try:
        # Dedicated profile prevents an existing Edge session from taking ownership.
        with tempfile.TemporaryDirectory(prefix="ZyraWindow-", ignore_cleanup_errors=True) as profile:
            window = subprocess.Popen([str(edge), "--app=" + url, "--user-data-dir=" + profile,
                                       "--no-first-run", "--no-default-browser-check",
                                       "--disable-background-mode", "--window-size=1320,900"])
            if window.wait() != 0:
                raise RuntimeError("Edge could not keep the ZYRA window open.")
    finally:
        stop(proc)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if sys.platform != "win32":
            raise
        ctypes.windll.user32.MessageBoxW(0, str(exc), "Start ZYRA", 0x10)
