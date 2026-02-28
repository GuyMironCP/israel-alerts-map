"""
Launcher: installs deps if needed, then starts the FastAPI server
and opens the browser automatically.
"""
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).parent
BACKEND = ROOT / "backend"
REQ = ROOT / "requirements.txt"
PORT = 8765
URL = f"http://localhost:{PORT}"


def install_deps():
    print("📦 Checking dependencies...")
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", "-r", str(REQ), "-q"],
        cwd=str(ROOT),
    )


def main():
    install_deps()
    print(f"\n🚀 Starting server on {URL}\n")

    import threading

    def open_browser():
        time.sleep(1.5)
        webbrowser.open(URL)

    threading.Thread(target=open_browser, daemon=True).start()

    # Run uvicorn
    subprocess.run(
        [
            sys.executable, "-m", "uvicorn",
            "main:app",
            "--host", "0.0.0.0",
            "--port", str(PORT),
            "--reload",
        ],
        cwd=str(BACKEND),
    )


if __name__ == "__main__":
    main()
