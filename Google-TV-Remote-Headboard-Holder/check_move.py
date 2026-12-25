import urllib.request
import json

csrf = "0cba5c8a-bd4e-40fc-be75-ab265b4f3a4c"
base = "http://127.0.0.1:59232/exa.language_server_pb.LanguageServerService"


def call_rpc(method, payload):
    req = urllib.request.Request(
        f"{base}/{method}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-codeium-csrf-token": csrf,
            "Connect-Protocol-Version": "1",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')}"
    except Exception as e:
        return f"ERR: {e}"


# Delete the test fork first
print("Delete test fork:", call_rpc("DeleteCascadeTrajectory", {"cascadeId": "7e70faf3-0429-49f9-bf6f-3272a9afad16"}))
