"""Upload files to Google Drive (resumable, any size) and print the share link.

First run opens a browser for one Google sign-in; the token is saved to token_drive.json.
    python scripts/drive_upload.py --auth
    python scripts/drive_upload.py --folder FOLDER_ID file1.mp4 [file2.mp4 ...]
"""
import argparse, os, sys
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCOPES = ["https://www.googleapis.com/auth/drive"]
TOKEN = os.path.join(ROOT, "token_drive.json")

def creds():
    c = Credentials.from_authorized_user_file(TOKEN, SCOPES) if os.path.exists(TOKEN) else None
    if c and c.expired and c.refresh_token:
        c.refresh(Request())
    if not c or not c.valid:
        flow = InstalledAppFlow.from_client_secrets_file(os.path.join(ROOT, "credentials.json"), SCOPES)
        c = flow.run_local_server(port=8765, prompt="consent", open_browser=False, timeout_seconds=600,
                                  authorization_prompt_message="AUTH_URL {url}")
    open(TOKEN, "w").write(c.to_json())
    return c

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth", action="store_true"); ap.add_argument("--folder"); ap.add_argument("files", nargs="*")
    a = ap.parse_args()
    svc = build("drive", "v3", credentials=creds())
    me = svc.about().get(fields="user(emailAddress)").execute()["user"]["emailAddress"]
    print("signed in as", me, flush=True)
    for f in a.files:
        media = MediaFileUpload(f, mimetype="video/mp4" if f.endswith(".mp4") else None, chunksize=16 * 1024 * 1024, resumable=True)
        req = svc.files().create(body={"name": os.path.basename(f), "parents": [a.folder]} if a.folder else {"name": os.path.basename(f)},
                                 media_body=media, fields="id,webViewLink")
        resp = None
        while resp is None:
            st, resp = req.next_chunk()
            if st:
                print(f"  {os.path.basename(f)}: {int(st.progress() * 100)}%", flush=True)
        print("uploaded", os.path.basename(f), "->", resp["webViewLink"], flush=True)

if __name__ == "__main__":
    main()
