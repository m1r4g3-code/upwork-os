"""
Run this once to upgrade the Gmail token to include draft creation.
It will open your browser — sign in with adekoyaemmanuel15@gmail.com and approve.
"""
import os
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
import json

CREDENTIALS_PATH = r"c:\Users\HomePC\Documents\Upwork OS\credentials.json"
TOKEN_PATH = r"c:\Users\HomePC\Documents\Upwork OS\token.json"

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.compose",
]

flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
creds = flow.run_local_server(port=0)

with open(TOKEN_PATH, "w") as f:
    f.write(creds.to_json())

print("Token upgraded. You can now create drafts.")
print(f"Scopes: {creds.scopes}")
