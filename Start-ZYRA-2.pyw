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


def launch_edge(edge, url, profile):
    # Edge may hand off to another process and exit immediately.
    # Only the controller owns the lifetime of the Streamlit server.
    subprocess.Popen([str(edge), "--app=" + url, "--user-data-dir=" + profile,
                      "--no-first-run", "--no-default-browser-check",
                      "--disable-background-mode", "--window-size=1320,900"])


def main():
    import tkinter as tk
    import webbrowser
    root = Path(__file__).resolve().parent
    script = root / "zyra_inbox" / "zyra4_security.py"
    python = root / ".venv" / "Scripts" / "python.exe"
    if not script.is_file() or not python.is_file():
        raise RuntimeError("Place this launcher in your Zyra folder beside .venv and zyra_inbox. It needs .venv\\Scripts\\python.exe and zyra_inbox\\zyra4_security.py.")
    candidates = [Path(os.environ[k]) / "Microsoft/Edge/Application/msedge.exe"
                  for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") if k in os.environ]
    edge = next((p for p in candidates if p.is_file()), None)
    ui = tk.Tk()
    ui.title("ZYRA Control")
    ui.configure(bg="#0c1421")
    ui.resizable(False, False)
    def label(text, color, size):
        el = tk.Label(ui, text=text, bg="#0c1421", fg=color, font=("Segoe UI",size),
                      justify="left", wraplength=420)
        el.pack(anchor="w",padx=22,pady=5)
        return el
    label("ZYRA   /   Priority inbox","#66e4c7",16)
    status = label("Starting your local inbox…","#edf3ff",11)
    address = label("","#99b6cf",10)
    label("Minimize this window while using ZYRA. Closing it stops the inbox. Save any drafts first.","#c4d8ec",10)
    bar = tk.Frame(ui,bg="#0c1421")
    bar.pack(padx=20,pady=18)
    def button(text, fn):
        tk.Button(bar,text=text,command=fn,padx=10,pady=6,relief="flat",
                  bg="#66e4c7",fg="#0c1421").pack(side="left",padx=3)
    ui.update_idletasks()
    proc = None
    with tempfile.TemporaryDirectory(prefix="ZyraWindow-", ignore_cleanup_errors=True) as profile:
        try:
            def open_inbox(browser=False):
                nonlocal proc
                try:
                    if proc is None or proc.poll() is not None:
                        status.config(text="Starting your local inbox…")
                        ui.update_idletasks()
                        proc, url = serve(root, python, script)
                        address.config(text=url)
                    url = address.cget("text")
                    status.config(text="Inbox server running")
                    if edge and not browser:
                        launch_edge(edge, url, profile)
                    elif not webbrowser.open(url, new=1):
                        status.config(text="Open the address below in your browser.")
                except Exception as exc:
                    status.config(text=str(exc))
            def check():
                if proc is not None and proc.poll() is not None:
                    status.config(text=f"Server stopped (code {proc.returncode}). Select Open inbox to restart.")
                    address.config(text="")
                ui.after(1500, check)
            button("Open inbox", open_inbox)
            button("Open in browser", lambda: open_inbox(True))
            button("Stop ZYRA", ui.destroy)
            ui.after(150, open_inbox)
            ui.after(1500, check)
            ui.mainloop()
        finally:
            if proc is not None:
                stop(proc)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if sys.platform != "win32":
            raise
        ctypes.windll.user32.MessageBoxW(0, str(exc), "Start ZYRA", 0x10)
