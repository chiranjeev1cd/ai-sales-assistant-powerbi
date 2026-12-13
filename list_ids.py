"""List the workspaces and semantic models the app can access (uses the same .env)."""
import os

import msal
import requests
from dotenv import load_dotenv

load_dotenv()

app = msal.ConfidentialClientApplication(
    os.environ["CLIENT_ID"],
    authority=f"https://login.microsoftonline.com/{os.environ['TENANT_ID']}",
    client_credential=os.environ["CLIENT_SECRET"],
)
token = app.acquire_token_for_client(
    scopes=["https://analysis.windows.net/powerbi/api/.default"]
)
if "access_token" not in token:
    raise SystemExit(f"Login failed: {token.get('error_description')}")

headers = {"Authorization": f"Bearer {token['access_token']}"}
base = "https://api.powerbi.com/v1.0/myorg/groups"


def get(url):
    response = requests.get(url, headers=headers, timeout=60)
    if not response.ok:
        raise SystemExit(f"Failed ({response.status_code}): {response.text}")
    return response.json()["value"]


workspaces = get(base)
if not workspaces:
    print("The app cannot see any workspace. Add it to the workspace as Member.")

for ws in workspaces:
    print(f"\nWorkspace: {ws['name']}\n  WORKSPACE_ID={ws['id']}")
    for ds in get(f"{base}/{ws['id']}/datasets"):
        print(f"  Model: {ds['name']}\n    DATASET_ID={ds['id']}")
