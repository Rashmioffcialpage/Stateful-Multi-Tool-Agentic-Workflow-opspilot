from getpass import getpass
from pathlib import Path
from urllib.parse import urlparse
from importlib.metadata import version
from dotenv import set_key

host = input("Langfuse Base URL / Host: ").strip().rstrip("/")
url = urlparse(host)
if url.scheme != "https" or not url.netloc or url.username:
    raise SystemExit("Enter the HTTPS host shown in your Langfuse project.")

public_key = getpass("Paste Langfuse PUBLIC key (hidden): ").strip()
secret_key = getpass("Paste Langfuse SECRET key (hidden): ").strip()

if not public_key or not secret_key:
    raise SystemExit("Both keys are required; nothing saved.")

path = Path(__file__).resolve().parent / ".env"
path.touch(mode=0o600, exist_ok=True)
path.chmod(0o600)

set_key(str(path), "LANGFUSE_BASE_URL", host)
set_key(str(path), "LANGFUSE_PUBLIC_KEY", public_key)
set_key(str(path), "LANGFUSE_SECRET_KEY", secret_key)

print("Langfuse version:", version("langfuse"))
print("PASS — Langfuse settings saved locally.")
