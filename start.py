"""
Launcher for the Israel Alert Map.

  python start.py            — local only (opens browser on this PC)
  python start.py --tunnel   — local + Cloudflare tunnel with QR code for mobile
"""
import re
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).parent
BACKEND = ROOT / "backend"
REQ = ROOT / "requirements.txt"
PORT = 8765
LOCAL_URL = f"http://localhost:{PORT}"
TUNNEL_FLAG = "--tunnel" in sys.argv


def install_deps():
    print("📦 Checking dependencies...")
    pkgs = ["-r", str(REQ)]
    if TUNNEL_FLAG:
        pkgs += ["qrcode"]
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", *pkgs, "-q"],
        cwd=str(ROOT),
    )


def print_qr(url: str):
    """Print an ASCII QR code for the given URL."""
    try:
        import qrcode
        qr = qrcode.QRCode(border=2)
        qr.add_data(url)
        qr.make(fit=True)
        qr.print_ascii(invert=True)
    except Exception:
        pass  # qrcode not available — URL already printed above


def start_tunnel():
    """Launch cloudflared, wait for the public URL, then print it + QR code."""
    print("🌐 Starting Cloudflare tunnel...")
    try:
        proc = subprocess.Popen(
            ["cloudflared", "tunnel", "--url", LOCAL_URL],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,   # merge stderr into stdout
            text=True,
            bufsize=1,
        )
    except FileNotFoundError:
        print("\n⚠️  cloudflared not found — is it installed and on your PATH?")
        print("    Download: https://github.com/cloudflare/cloudflared/releases/latest\n")
        return

    pattern = re.compile(r"https://[\w.-]+\.trycloudflare\.com")
    found = False
    for line in proc.stdout:
        print(f"[cloudflared] {line}", end="")  # show all output for debugging
        if not found:
            m = pattern.search(line)
            if m:
                found = True
                public_url = m.group(0)
                bar = "=" * 54
                print(f"\n{bar}")
                print(f"  📱 Open on your phone: {public_url}")
                print(f"{bar}")
                print_qr(public_url)
                print(f"{bar}\n")

    proc.wait()


def main():
    install_deps()

    if TUNNEL_FLAG:
        # Give the server a moment to start before launching the tunnel
        threading.Thread(target=lambda: (time.sleep(2), start_tunnel()), daemon=True).start()
    else:
        # Desktop-only mode: open browser automatically
        threading.Thread(target=lambda: (time.sleep(1.5), webbrowser.open(LOCAL_URL)), daemon=True).start()

    print(f"\n🚀 Server starting on {LOCAL_URL}")
    if TUNNEL_FLAG:
        print("   Tunnel URL will appear below in a moment...\n")
    else:
        print("   Opening browser...\n")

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
