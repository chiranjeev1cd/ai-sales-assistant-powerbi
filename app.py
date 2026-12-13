"""Local web app. Run: python -m uvicorn app:app --reload"""
import csv
import io
import json
import os
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from google import genai
from pydantic import BaseModel, Field

from executive_summary import build_summary, fetch_metrics, get_token

app = FastAPI()
HERE = Path(__file__).parent


@app.get("/")
def home():
    return FileResponse(HERE / "index.html")


@app.get("/api/embed")
def embed():
    try:
        headers = {"Authorization": f"Bearer {get_token()}"}
    except SystemExit as error:
        raise HTTPException(500, str(error))
    base = f"https://api.powerbi.com/v1.0/myorg/groups/{os.environ['WORKSPACE_ID']}/reports"
    listing = requests.get(base, headers=headers, timeout=60)
    if not listing.ok:
        raise HTTPException(listing.status_code, listing.text)
    reports = [r for r in listing.json()["value"] if r.get("datasetId") == os.environ["DATASET_ID"]]
    wanted = os.getenv("REPORT_ID")
    report = next((r for r in reports if not wanted or r["id"] == wanted), None)
    if not report:
        raise HTTPException(404, "No report found for this model in the workspace.")
    result = requests.post(
        f"{base}/{report['id']}/GenerateToken",
        headers=headers, json={"accessLevel": "View"}, timeout=60,
    )
    if not result.ok:
        raise HTTPException(result.status_code, result.text)
    return {"reportId": report["id"], "embedUrl": report["embedUrl"], "token": result.json()["token"]}


@app.post("/api/summary")
def summary():
    try:
        return {"summary": build_summary()[1]}
    except (Exception, SystemExit) as error:
        raise HTTPException(500, str(error))


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)


@app.post("/api/ask")
def ask(body: Question):
    try:
        data = fetch_metrics()
        prompt = f"""You are a retail sales analyst. Answer the question using ONLY this JSON.
For factual questions the JSON cannot answer, say so and name what data is missing.
For questions about priorities or next steps, rank the biggest comparable-sales declines
by amount (Comparable Sales LY minus Comparable Sales) and suggest what to check there.
Present possible causes only as things to check, never as facts.
YoY is a fraction and compares Comparable Sales with Comparable Sales LY over the same dates.
Sell-through covers all periods. No currency symbol.
Write changes as percentages with one decimal, such as "down 45.3%", never as fractions.
Give a direct answer first and leave out anything the question did not ask about. Under 100 words, plain text.

DATA: {json.dumps(data, default=str)}

QUESTION: {body.question}"""
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        reply = client.interactions.create(
            model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"), input=prompt
        )
        return {"answer": reply.output_text}
    except (Exception, SystemExit) as error:
        raise HTTPException(500, str(error))


@app.get("/api/export/{kind}")
def export(kind: str):
    """Comparison table built from query results, not from AI text."""
    if kind not in ("csv", "md"):
        raise HTTPException(404, "Use csv or md.")
    data = fetch_metrics()
    header = ["Group", "Name", "Comparable Sales", "Comparable Sales LY", "Growth %"]
    rows = []
    for group, key, column in (
        ("Region", "latest_year_by_region", "Site_Details[Region]"),
        ("Category", "latest_year_by_category", "Product_Information[Category]"),
    ):
        for r in data[key]:
            yoy = r["[YoY]"]
            rows.append([
                group, r[column], r["[Comparable Sales]"], r["[Comparable Sales LY]"],
                "" if yoy is None else round(yoy * 100, 2),
            ])
    if kind == "csv":
        buffer = io.StringIO()
        csv.writer(buffer).writerows([header] + rows)
        content = buffer.getvalue()
    else:
        lines = [header, ["---"] * len(header)] + rows
        content = "\n".join("| " + " | ".join(map(str, line)) + " |" for line in lines)
    return Response(
        content,
        media_type="text/plain",
        headers={"Content-Disposition": f"attachment; filename=comparison.{kind}"},
    )
