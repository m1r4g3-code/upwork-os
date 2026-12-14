"""
linkedin_auth.py — LinkedIn OAuth 2.0 flow

Handles token acquisition, storage, and refresh.
Tokens saved to .linkedin_token.json (never commit this file).

Usage:
  python scripts/linkedin_auth.py           # full OAuth flow (opens browser)
  python scripts/linkedin_auth.py --check   # verify stored token is valid
  python scripts/linkedin_auth.py --revoke  # delete stored token
"""

import json
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import (
    LINKEDIN_CLIENT_ID,
    LINKEDIN_CLIENT_SECRET,
    LINKEDIN_REDIRECT_URI,
    LINKEDIN_TOKEN_FILE,
    ROOT,
)

TOKEN_PATH = ROOT / LINKEDIN_TOKEN_FILE

AUTH_URL   = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN_URL  = "https://www.linkedin.com/oauth/v2/accessToken"
PROFILE_URL = "https://api.linkedin.com/v2/userinfo"

# Scopes available without Marketing Developer Platform approval.
# r_ads, r_ads_reporting, r_organization_social all require MDP — request those later.
SCOPES = [
    "openid",
    "profile",
    "email",
]


# ── Token storage ─────────────────────────────────────────────────────────────

def save_token(token_data: dict):
    token_data["saved_at"] = int(time.time())
    TOKEN_PATH.write_text(json.dumps(token_data, indent=2))
    print(f"Token saved to {TOKEN_PATH}")


def load_token() -> dict | None:
    if not TOKEN_PATH.exists():
        return None
    try:
        return json.loads(TOKEN_PATH.read_text())
    except Exception:
        return None


def is_token_valid(token: dict) -> bool:
    if not token or "access_token" not in token:
        return False
    saved_at  = token.get("saved_at", 0)
    expires_in = token.get("expires_in", 3600)
    # Flag as expired 5 minutes early
    return (time.time() - saved_at) < (expires_in - 300)


def get_valid_token() -> str | None:
    token = load_token()
    if token and is_token_valid(token):
        return token["access_token"]
    # LinkedIn OAuth 2.0 tokens are not refreshable via refresh_token in most plans.
    # Re-auth is required when the token expires.
    return None


# ── OAuth callback server ─────────────────────────────────────────────────────

_auth_code: str | None = None
_auth_error: str | None = None


class _CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global _auth_code, _auth_error
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        if "code" in params:
            _auth_code = params["code"][0]
            body = b"<h2>Authorized. You can close this tab.</h2>"
            self.send_response(200)
        elif "error" in params:
            _auth_error = params.get("error_description", ["unknown error"])[0]
            body = f"<h2>Error: {_auth_error}</h2>".encode()
            self.send_response(400)
        else:
            body = b"<h2>Unknown callback.</h2>"
            self.send_response(400)

        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # silence request logs


def _run_local_server(port: int = 8080):
    server = HTTPServer(("localhost", port), _CallbackHandler)
    server.handle_request()
    server.server_close()


# ── OAuth flow ────────────────────────────────────────────────────────────────

def authorize():
    if not LINKEDIN_CLIENT_ID or not LINKEDIN_CLIENT_SECRET:
        print("ERROR: LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET must be set in .env")
        sys.exit(1)

    params = {
        "response_type": "code",
        "client_id":     LINKEDIN_CLIENT_ID,
        "redirect_uri":  LINKEDIN_REDIRECT_URI,
        "scope":         " ".join(SCOPES),
        "state":         "iris_linkedin_auth",
    }
    auth_url = f"{AUTH_URL}?{urlencode(params)}"

    print(f"\nOpening browser for LinkedIn authorization...")
    print(f"If browser does not open, visit:\n  {auth_url}\n")
    # Force open in default browser (not app) on Windows
    import subprocess, os
    try:
        if os.name == "nt":
            subprocess.Popen(["cmd", "/c", "start", "", auth_url], shell=False)
        else:
            webbrowser.open(auth_url)
    except Exception:
        webbrowser.open(auth_url)

    print("Waiting for callback on http://localhost:8080/callback ...")
    _run_local_server()

    if _auth_error:
        print(f"Authorization failed: {_auth_error}")
        sys.exit(1)

    if not _auth_code:
        print("No authorization code received.")
        sys.exit(1)

    # Exchange code for token
    resp = requests.post(TOKEN_URL, data={
        "grant_type":    "authorization_code",
        "code":          _auth_code,
        "redirect_uri":  LINKEDIN_REDIRECT_URI,
        "client_id":     LINKEDIN_CLIENT_ID,
        "client_secret": LINKEDIN_CLIENT_SECRET,
    }, timeout=15)

    if resp.status_code != 200:
        print(f"Token exchange failed: {resp.status_code} {resp.text}")
        sys.exit(1)

    token_data = resp.json()
    save_token(token_data)

    # Verify identity
    me = requests.get(PROFILE_URL, headers={"Authorization": f"Bearer {token_data['access_token']}"}, timeout=10)
    if me.ok:
        info = me.json()
        name  = f"{info.get('given_name', '')} {info.get('family_name', '')}".strip()
        email = info.get("email", "")
        print(f"\nAuthorized as: {name} ({email})")
    else:
        print(f"\nToken obtained. (Profile fetch failed: {me.status_code})")

    print(f"\nScopes granted may not include r_ads/r_ads_reporting unless Marketing Developer Platform is approved.")
    print("Token expires in:", token_data.get("expires_in", "unknown"), "seconds")
    return token_data["access_token"]


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    args = set(sys.argv[1:])

    if "--revoke" in args:
        if TOKEN_PATH.exists():
            TOKEN_PATH.unlink()
            print("Token deleted.")
        else:
            print("No token file found.")
        sys.exit(0)

    if "--check" in args:
        token = load_token()
        if not token:
            print("No token stored. Run: python scripts/linkedin_auth.py")
            sys.exit(1)
        if is_token_valid(token):
            saved_at   = token.get("saved_at", 0)
            expires_in = token.get("expires_in", 3600)
            remaining  = int((saved_at + expires_in) - time.time())
            print(f"Token valid. Expires in ~{remaining // 60} minutes.")
        else:
            print("Token expired. Re-run: python scripts/linkedin_auth.py")
            sys.exit(1)
        sys.exit(0)

    # Default: full auth flow
    authorize()
