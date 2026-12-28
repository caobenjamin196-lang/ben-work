"""Local stdio client. The Agent never receives the bearer credential as a tool argument."""
import os
import httpx
from mcp.server.fastmcp import FastMCP
from agent_api import Meal, MealEntry, Exercise, Revision, LabelQuery
from datetime import date

mcp=FastMCP("Nutrition diary")

def call(path, payload=None):
    with httpx.Client(base_url="http://127.0.0.1:"+str(int(os.environ.get("DIARY_PORT","8765"))),trust_env=False,timeout=15,
                      headers={"Authorization":"Bearer "+os.environ["DIARY_TOKEN"]}) as client:
        response=client.get(path) if payload is None else client.post(path,json=payload.model_dump(mode="json"))
        return {"status":response.status_code,"result":response.json()}

@mcp.tool()
def lookup_food_label(request:LabelQuery)->dict:
    """For ingredients search by words, confirm exact candidate and raw/cooked state, then pass its FDC:ID as query in grams. Set market to the user stated sales country CN/UY/AR/MX/BR/CO/PE/CL, never infer from barcode. For packaged food, look up full brand + product or GTIN, amount and g, ml or serving (standard menu portion). Use personal only with consent and labels:read. External barcode preview sends GTIN to Open Food Facts ONLY with specific consent and barcode:external scope. Credit Open Food Facts (ODbL), link source, verify preview against packaging, never auto-save. Clarify other results with the user. Never writes."""
    return call("/v1/labels/lookup",request)

@mcp.tool()
def preview_meal(meal:Meal)->dict:
    """Preview only. Supply weighed ingredients or estimates with totals per serving. Show review warnings."""
    return call("/v1/preview",meal)

@mcp.tool()
def log_meal(entry:MealEntry)->dict:
    """Log an authorized meal. Reuse the same UUID on retries. status "pending" means it is NOT counted yet: tell the user what review says and ask them to confirm it in the app. You cannot confirm it yourself."""
    return call("/v1/meals",entry)

@mcp.tool()
def log_exercise(entry:Exercise)->dict:
    """Log completed activity with net kcal. Reuse the same UUID on retries. status "pending" waits for the user in the app."""
    return call("/v1/exercise",entry)

@mcp.tool()
def daily_summary(day:date)->dict:
    """Read food and activity totals for the specified local date. "pending" counts entries that wait for the user and are not in the totals."""
    return call("/v1/summary/"+day.isoformat())

@mcp.tool()
def period_summary(start:date, end:date)->dict:
    """Read 1 to 31 inclusive days. Days with no entries are missing data, not fasting."""
    return call(f"/v1/range/{start.isoformat()}/{end.isoformat()}")

@mcp.tool()
def revise_entry(edit:Revision)->dict:
    """Only on explicit user request. Full replacement with same UUID, or null to move own entry to trash. status "pending" means the diary keeps the old version until the user agrees in the app."""
    return call("/v1/revise",edit)

if __name__=="__main__":
    mcp.run(transport="stdio")
