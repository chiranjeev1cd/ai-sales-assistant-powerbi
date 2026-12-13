# AI Sales Assistant for Power BI

A local web app that shows a Power BI Embedded sales report next to an AI assistant. It reads live metrics from the semantic model and explains them in plain English.

## Features
- One-click executive summary with suggested actions
- Follow-up questions on key sales metrics
- Regional and category comparison, downloadable as CSV or Markdown

## How it works
1. Python signs in with a Microsoft Entra service principal (MSAL).
2. Fixed DAX queries run on the semantic model through the Power BI `executeQueries` REST API.
3. The aggregated results go to the Gemini API, which writes the explanation. It does not write DAX or query the model itself.

**Stack:** Power BI, DAX, Power BI Embedded, Python, FastAPI, MSAL, Gemini API, JavaScript

## Data
[Retail Insights: Sales, Inventory & Customer](https://www.kaggle.com/datasets/carebymanu/retail-insights-sales-inventory-and-customer-etc) from Kaggle. The data is not included here. Check its licence before reusing it.

The model needs these measures: `Total Sales`, `Sales Comparable`, `Sales LY`, `YoY Growth %`, `Basket Size`, `Sell Through %`.

## Setup
1. Publish the model and report to a Power BI workspace.
2. Register an app in Microsoft Entra ID and create a client secret.
3. In the Power BI admin portal, enable the Dataset Execute Queries REST API and service principal access.
4. Add the app to the workspace as a Member.
5. Create a `.env` file:

```
TENANT_ID=
CLIENT_ID=
CLIENT_SECRET=
WORKSPACE_ID=
DATASET_ID=
GEMINI_API_KEY=
```

6. Install and run:

```
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

7. Open http://127.0.0.1:8000. Use `python list_ids.py` to find your workspace and dataset IDs.

## A lesson from building it
The first growth measure showed +71% because it compared different date ranges. Comparing the same dates (2 April to 14 May) showed a 45% decline. Validate the measures before letting AI explain them.

## Limitations
- For local demonstration only: the web app has no user login.
- Row-level security is not supported, because the query API does not allow service principals on models that use it.
- Questions are limited to the metrics the fixed queries return.
- Basket size is estimated from customer, date and store, as there is no bill ID.
- Sell-through covers all periods, since inventory has no dates.
- AI answers can contain mistakes. Check important figures against the report.

## Next
User sign-in with row-level security.
