import sys, json, os
from pathlib import Path

try:
    data = json.load(sys.stdin)
    cmd = data.get("tool_input", {}).get("command", "")
except Exception:
    sys.exit(0)

if "git push" not in cmd:
    sys.exit(0)

# Autorizovany push: soubor .claude/push-ok existuje
auth_file = Path(__file__).parent.parent / "push-ok"
if auth_file.exists():
    auth_file.unlink()
    sys.exit(0)

print("STOP: git push je zakazan bez pokynu uzivatele. Rekni 'pushni'.", file=sys.stderr)
sys.exit(2)
