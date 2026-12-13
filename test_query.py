"""Run one DAX query against the published Power BI semantic model.

Setup:  pip install msal requests python-dotenv
Create a file named .env next to this script:

TENANT_ID=...
CLIENT_ID=...
CLIENT_SECRET=...
WORKSPACE_ID=...
DATASET_ID=...

Never share or commit the .env file.
"""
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

DAX = """
EVALUATE
SUMMARIZECOLUMNS (
    'Date'[Year],
    "Total Sales", [Total Sales],
    "YoY Growth", [YoY Growth %]
)
"""

url = (
    "https://api.powerbi.com/v1.0/myorg/"
    f"groups/{os.environ['WORKSPACE_ID']}/"
    f"datasets/{os.environ['DATASET_ID']}/executeQueries"
)
response = requests.post(
    url,
    headers={"Authorization": f"Bearer {token['access_token']}"},
    json={"queries": [{"query": DAX}], "serializerSettings": {"includeNulls": True}},
    timeout=60,
)
if not response.ok:
    raise SystemExit(f"Query failed ({response.status_code}): {response.text}")

for row in response.json()["results"][0]["tables"][0]["rows"]:
    print(row)
