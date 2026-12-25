import sqlite3
import time
import urllib.request
import json
import subprocess
import re

conv_id = "0a180d17-a483-4454-8d0f-bcb376953cad"
dup_id = "7e70faf3-0429-49f9-bf6f-3272a9afad16"
old_proj_id = b"a87740e8-7d63-412a-a5ca-1129bea6c5fa"
new_proj_id = b"b94c51e7-8123-49a2-9e55-c82a7f3194d0"
new_proj_id_str = "b94c51e7-8123-49a2-9e55-c82a7f3194d0"
new_ws_uris = '["file:///c%3A/Users/me/OneDrive/Documents/AntiGravity/Google-Remote-Holder"]'


def get_ls_info():
    try:
        out = subprocess.check_output(
            ["powershell", "-Command", "Get-CimInstance Win32_Process -Filter \"Name='language_server.exe'\" | Select-Object ProcessId, CommandLine | ConvertTo-Json"],
            text=True,
        )
        info = json.loads(out)
        if isinstance(info, list):
            info = info[0]
        pid = info["ProcessId"]
        cmd = info["CommandLine"]
        m = re.search(r"--csrf_token\s+([0-9a-fA-F-]+)", cmd)
        csrf = m.group(1) if m else ""
        ports_out = subprocess.check_output(
            ["powershell", "-Command", f"Get-NetTCPConnection -OwningProcess {pid} -State Listen | Select-Object -ExpandProperty LocalPort | ConvertTo-Json"],
            text=True,
        )
        ports = json.loads(ports_out)
        if not isinstance(ports, list):
            ports = [ports]
        return csrf, ports
    except Exception:
        return None, []


def rpc_call(csrf, ports, method, payload):
    for port in ports:
        url = f"http://127.0.0.1:{port}/exa.language_server_pb.LanguageServerService/{method}"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-codeium-csrf-token": csrf, "Connect-Protocol-Version": "1"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=2) as resp:
                return resp.read().decode("utf-8")
        except Exception:
            pass
    return None


# 1. Wait 4 seconds for the current turn to complete and flush
time.sleep(4)

csrf, ports = get_ls_info()
if csrf and ports:
    # Delete the duplicate forked conversation
    rpc_call(csrf, ports, "DeleteCascadeTrajectory", {"cascadeId": dup_id})

# Also remove duplicate from SQLite if present
for attempt in range(5):
    try:
        conn1 = sqlite3.connect(r"C:\Users\me\.gemini\antigravity\conversation_summaries.db")
        c1 = conn1.cursor()
        c1.execute("DELETE FROM conversation_summaries WHERE conversation_id=?", (dup_id,))
        c1.execute("DELETE FROM conversations_fts WHERE conversation_id=?", (dup_id,))

        c1.execute("SELECT raw_summary FROM conversation_summaries WHERE conversation_id=?", (conv_id,))
        row = c1.fetchone()
        if row and row[0]:
            raw_updated = row[0].replace(old_proj_id, new_proj_id)
            c1.execute(
                "UPDATE conversation_summaries SET project_id=?, workspace_uris=?, raw_summary=? WHERE conversation_id=?",
                (new_proj_id_str, new_ws_uris, raw_updated, conv_id),
            )
        c1.execute(
            "UPDATE conversations_fts SET workspace=?, project=? WHERE conversation_id=? AND chunk_index=-1",
            ("Google-Remote-Holder", "Google-Remote-Holder", conv_id),
        )

        # Install SQLite triggers so any future UPDATE by language_server while in-memory cache is old
        # automatically preserves Google-Remote-Holder!
        c1.execute("DROP TRIGGER IF EXISTS keep_google_remote_holder_proj_update")
        c1.execute(f"""
        CREATE TRIGGER keep_google_remote_holder_proj_update
        AFTER UPDATE ON conversation_summaries
        WHEN NEW.conversation_id = '{conv_id}' AND NEW.project_id != '{new_proj_id_str}'
        BEGIN
            UPDATE conversation_summaries
            SET project_id = '{new_proj_id_str}',
                workspace_uris = '{new_ws_uris}',
                raw_summary = replace(NEW.raw_summary, X'{old_proj_id.hex()}', X'{new_proj_id.hex()}')
            WHERE conversation_id = '{conv_id}';
        END;
        """)
        conn1.commit()
        conn1.close()

        conn2 = sqlite3.connect(rf"C:\Users\me\.gemini\antigravity\conversations\{conv_id}.db")
        c2 = conn2.cursor()
        c2.execute("SELECT data FROM trajectory_metadata_blob WHERE id='main'")
        row2 = c2.fetchone()
        if row2 and row2[0]:
            blob_updated = row2[0].replace(old_proj_id, new_proj_id)
            c2.execute("UPDATE trajectory_metadata_blob SET data=? WHERE id='main'", (blob_updated,))

        c2.execute("DROP TRIGGER IF EXISTS keep_google_remote_holder_traj_blob")
        c2.execute(f"""
        CREATE TRIGGER keep_google_remote_holder_traj_blob
        AFTER UPDATE ON trajectory_metadata_blob
        WHEN NEW.id = 'main'
        BEGIN
            UPDATE trajectory_metadata_blob
            SET data = replace(NEW.data, X'{old_proj_id.hex()}', X'{new_proj_id.hex()}')
            WHERE id = 'main';
        END;
        """)
        conn2.commit()
        conn2.close()
    except Exception:
        pass
    time.sleep(2)

# Now restart language_server.exe so its in-memory cache reloads cleanly from the updated SQLite DB!
subprocess.run(["powershell", "-Command", "Stop-Process -Name language_server -Force -ErrorAction SilentlyContinue"])
