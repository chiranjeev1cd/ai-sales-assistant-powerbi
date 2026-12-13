"""Read aggregated metrics from Power BI and ask Gemini for an executive summary.

Setup:  python -m pip install -U google-genai
Add to .env:  GEMINI_API_KEY=...
"""
import json
import os

import msal
import requests
from dotenv import load_dotenv
from google import genai

load_dotenv()

# Latest year that has sales, used to filter the breakdowns
LATEST = "TREATAS ( { YEAR ( MAX ( Sales_Data[Date] ) ) }, 'Date'[Year] )"
COMPARE = (
    '"Total Sales", [Total Sales], "Comparable Sales", [Sales Comparable], '
    '"Comparable Sales LY", [Sales LY], "YoY", [YoY Growth %]'
)

QUERIES = {
    "by_year": """EVALUATE SUMMARIZECOLUMNS ( 'Date'[Year], {c},
        "Basket Size", [Basket Size] )""",
    "latest_year_by_region": "EVALUATE SUMMARIZECOLUMNS ( Site_Details[Region], {f}, {c} )",
    "latest_year_by_category": "EVALUATE SUMMARIZECOLUMNS ( Product_Information[Category], {f}, {c} )",
    "sell_through_all_periods": 'EVALUATE ROW ( "Sell Through", [Sell Through %] )',
    "data_dates": """EVALUATE ROW ( "First Sale", MIN ( Sales_Data[Date] ),
        "Last Sale", MAX ( Sales_Data[Date] ) )""",
}


def get_token():
    app = msal.ConfidentialClientApplication(
        os.environ["CLIENT_ID"],
        authority=f"https://login.microsoftonline.com/{os.environ['TENANT_ID']}",
        client_credential=os.environ["CLIENT_SECRET"],
    )
    result = app.acquire_token_for_client(
        scopes=["https://analysis.windows.net/powerbi/api/.default"]
    )
    if "access_token" not in result:
        raise SystemExit(f"Login failed: {result.get('error_description')}")
    return result["access_token"]


def run_dax(token, query):
    url = (
        "https://api.powerbi.com/v1.0/myorg/"
        f"groups/{os.environ['WORKSPACE_ID']}/"
        f"datasets/{os.environ['DATASET_ID']}/executeQueries"
    )
    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}"},
        json={"queries": [{"query": query}], "serializerSettings": {"includeNulls": True}},
        timeout=60,
    )
    if not response.ok:
        raise SystemExit(f"Query failed ({response.status_code}): {response.text}")
    return response.json()["results"][0]["tables"][0]["rows"]


def fetch_metrics():
    token = get_token()
    return {
        name: run_dax(token, q.format(c=COMPARE, f=LATEST))
        for name, q in QUERIES.items()
    }


def build_summary():
    metrics = fetch_metrics()

    prompt = f"""You are a retail sales analyst. Using ONLY the JSON below, write an
executive summary with: 1) three key findings, 2) three recommended actions.
Rules:
- Do not invent numbers or causes. Present possible reasons as things to check.
- YoY values are fractions (0.71 means 71%) and compare against the same period last year.
- Both years are partial. For growth, use only Comparable Sales against Comparable Sales LY,
  state the date window (derive it from data_dates) and never call it year-to-date.
- Do not compare Basket Size between years, because the periods differ.
- Basket size is estimated, and sell-through covers all periods.
- Do not add a currency symbol.
- Keep it under 200 words, in plain English.

{json.dumps(metrics, default=str)}"""

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    interaction = client.interactions.create(
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        input=prompt,
    )

    return metrics, interaction.output_text


def main():
    metrics, summary = build_summary()
    print(json.dumps(metrics, indent=2, default=str))
    print("\n=== EXECUTIVE SUMMARY ===\n")
    print(summary)
    with open("summary.md", "w", encoding="utf-8") as file:
        file.write(summary)


if __name__ == "__main__":
    main()
