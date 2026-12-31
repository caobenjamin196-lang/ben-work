"""Local stdio client. The Agent never receives the bearer credential as a tool argument."""
import os
import httpx
import chain_menu
from mcp.server.fastmcp import FastMCP
from agent_api import Meal, MealEntry, Exercise, Revision, LabelQuery
from datetime import date
from recipe_preview import Recipe, Drink
from cn_index import Query
from regional_catalog import MENU as REGIONAL, Entry
from latam_recipes import Request as RegionalRequest, DISHES
from home_dish import Dish, MENU

mcp=FastMCP("Nutrition diary")

def call(path, payload=None):
    with httpx.Client(base_url="http://127.0.0.1:"+str(int(os.environ.get("DIARY_PORT","8765"))),trust_env=False,timeout=15,
                      headers={"Authorization":"Bearer "+os.environ["DIARY_TOKEN"]}) as client:
        response=client.get(path) if payload is None else client.post(path,json=payload.model_dump(mode="json"))
        return {"status":response.status_code,"result":response.json()}

@mcp.tool()
def local_brands(market:str)->dict:
    """Verified local product names and unit grams by UY AR PE MX BR. Missing grams means units only. Never substitute another country."""
    return {k:v[:2] for k,v in chain_menu.ITEMS.get(market.upper(),{}).items()}

@mcp.tool()
def preview_local_product(request:chain_menu.Serving)->dict:
    """Choose exact market and item code using local_brands. Use consumed units OR consumed grams. Confirm local product and amount first. Read-only."""
    return call("/v1/latam/brand/preview",request)

@mcp.tool()
def regional_directory(market:str)->dict:
    """List local names for one country code UY AR MX BR CO PE CL VE. Use preview_directory_entry."""
    return {r["dish"]:bool(r["recipe_source"]) for r in REGIONAL.get(market.upper(),{}).values()}

@mcp.tool()
def preview_directory_entry(request:Entry)->dict:
    """Use exact country and dish. Ask only next_question.text in the user language, retain prior explicit answers and preview again. Never treat a scenario as input. First ask with country, dish and context. For home, supply actual grams and label overrides per 100g. For restaurant/chain request local label per 100g, reference, size_g, brand if chain. Never infer weights, use checked only on explicit confirmation. Read only."""
    return call("/v1/latam/catalog/preview",request)

@mcp.tool()
def regional_menu()->dict:
    """List supported country-specific dishes. No writes."""
    return {k:v[:2] for k,v in DISHES.items()}

@mcp.tool()
def preview_regional_dish(request:RegionalRequest)->dict:
    """Use regional_menu and exact country and dish. Ask only next_question.text in the user language, retain prior explicit answers and preview again. Never treat a scenario as input. Collect required weights, retained oil, sugar, extras and fraction one at a time. No inferred amounts. Only set checked after explicit confirmation, no writes."""
    return call("/v1/latam/preview",request)

@mcp.tool()
def reference_dish(request:Query)->dict:
    """Read-only Chinese guide lookup. Ask only next_question.text in the user language, retain prior explicit answers and preview again. Never treat a scenario as input. Pass exact dish first. Ask user to select variant id and confirm raw edible weights, proxies, oil_g, sugar_g and fraction. Set checked only after explicit confirmation. Never infer missing weights or record."""
    return call("/v1/home-dishes/reference",request)

@mcp.tool()
def list_home_dishes()->dict:
    """Supported Chinese names and aliases for read-only preview."""
    return {names[0]:list(names[1:]) for names in MENU.values()}

@mcp.tool()
def preview_home_dish(request:Dish)->dict:
    """Estimate one supported Chinese dish (see list_home_dishes). Ask only next_question.text in the user language, retain prior explicit answers and preview again. Never treat a scenario as input. First pass dish only. Show template assumptions. Stop optional prompts when next_question is null. Update grams by ingredient key, eggs OR net egg grams, oil_steps OR total oil, fraction eaten (0,1]. Do not infer an eaten portion or add rice. No writes."""
    return call("/v1/home-dishes/preview",request)

@mcp.tool()
def preview_recipe(recipe:Recipe)->dict:
    """Split one batch into weighed ingredients. Resolve questions with the user, then submit confirmed choices keyed by index with exact fragment and FDC:ID, fraction eaten and extras_checked for oils and sauces. Never invent amounts or save."""
    return call("/v1/recipes/preview",recipe)

@mcp.tool()
def preview_drink(drink:Drink)->dict:
    """Use full beverage kcal per 100 ml with consumed ml OR grams of pure ethanol for partial energy only. Never add the two or infer mixers."""
    return call("/v1/drinks/preview",drink)

@mcp.tool()
def lookup_food_label(request:LabelQuery)->dict:
    """For ingredients search by words, confirm exact candidate and raw/cooked state, then pass its FDC:ID as query in grams. Set market to the user stated sales country CN/UY/AR/MX/BR/CO/PE/CL/VE, never infer from barcode. For packaged food, look up full brand + product or GTIN, amount and g, ml or serving (standard menu portion). Use personal only with consent and labels:read. External barcode preview sends GTIN to Open Food Facts ONLY with specific consent and barcode:external scope. Credit Open Food Facts (ODbL), link source, verify preview against packaging, never auto-save. Clarify other results with the user. A null quality.grade needs verification. Never writes."""
    return call("/v1/labels/lookup",request)

@mcp.tool()
def preview_meal(meal:Meal)->dict:
    """Preview only. Supply weighed ingredients or estimates with totals per serving. Show quality.basis and review warnings. Grades describe sources, never accuracy percentages or permission to save."""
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
