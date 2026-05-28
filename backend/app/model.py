import base64
import json
import mimetypes
import os
import re
import sqlite3
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, TypedDict

from dotenv import load_dotenv
from groq import Groq
from langgraph.graph import END, START, StateGraph


ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT_DIR, "app", "store.db")

TOP_K = 8
MIN_SIMILARITY_SCORE = 55
WEB_RESULT_LIMIT = 5

ALLOWED_FABRICS = {
    "Cotton",
    "Denim",
    "Fleece",
    "Linen",
    "Polyester",
    "Rayon",
    "Wool",
}

PRODUCT_COLUMNS = [
    "id",
    "name",
    "category",
    "sub_category",
    "color",
    "size",
    "style",
    "fit",
    "fabric",
    "gender",
    "season",
    "price",
    "cost_price",
    "stock_quantity",
    "is_new_product",
    "created_at",
]


class AgentState(TypedDict, total=False):
    image_path: str
    fabric: str
    attributes: Dict[str, Any]
    similar_products: List[Dict[str, Any]]
    evidence_type: str
    past_behavior: Optional[Dict[str, Any]]
    market_research: Optional[Dict[str, Any]]
    advice: Dict[str, Any]


load_dotenv()
load_dotenv(os.path.join(ROOT_DIR, ".env"))


def get_groq_client():
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("GROQ_API_KEY is missing in .env")

    return Groq(api_key=api_key)


def get_tavily_api_key():
    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError("TAVILY_API_KEY is missing in .env")

    return api_key


def resolve_image_path(image_path):
    if os.path.exists(image_path):
        return image_path

    raise FileNotFoundError(f"Image not found: {image_path}")


def image_to_data_url(image_path):
    resolved_path = resolve_image_path(image_path)

    mime_type, _ = mimetypes.guess_type(resolved_path)
    mime_type = mime_type or "image/jpeg"

    with open(resolved_path, "rb") as image_file:
        encoded = base64.b64encode(image_file.read()).decode("utf-8")

    return resolved_path, f"data:{mime_type};base64,{encoded}"


def parse_json_response(content):
    content = content.strip().replace("```json", "").replace("```", "").strip()
    match = re.search(r"\{.*\}", content, re.DOTALL)

    if not match:
        raise ValueError(f"No JSON found in model response:\n{content}")

    return json.loads(match.group(0))


def normalize(value):
    if value is None:
        return None

    return str(value).strip().lower()


def product_to_dict(product):
    return dict(zip(PRODUCT_COLUMNS, product))


def extract_image_attributes(image_path):
    resolved_path, data_url = image_to_data_url(image_path)
    print(f"\n[1/5] Analyzing image: {resolved_path}")

    prompt = """
You are a fashion product image analyzer.

Analyze the main clothing item in the image and return ONLY valid JSON.

Return this exact schema:
{
  "category": "Clothing",
  "sub_category": null,
  "color": null,
  "fit": null,
  "style": null,
  "gender": null,
  "season": null,
  "keywords": []
}

Allowed values:
sub_category:
- If it matches existing inventory, use one of: T-Shirt, Shirt, Jeans, Hoodie, Jacket, Shorts, Suit
- If it is a new product type, use the real visible type, for example: Dress, Skirt, Blazer, Top, Saree, Co-ord Set

fit: Oversized, Slim, Regular, Relaxed, Straight
style: Streetwear, Casual, Minimal, Formal, Ethnic, Sporty
gender: Men, Women, Unisex
season: Summer, Winter, All Season, Festive

Rules:
- Return only JSON.
- Do not add explanation.
- Use null only if the detail is truly not visible or inferable.
- Do not guess fabric from the image.
- keywords must describe the visible product.
"""

    response = get_groq_client().chat.completions.create(
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }
        ],
        temperature=0,
    )

    return parse_json_response(response.choices[0].message.content)


def similarity_score(product, attributes):
    product_data = product_to_dict(product)

    score = 0

    weights = [
        ("sub_category", 45),
        ("fabric", 25),
        ("color", 15),
        ("fit", 10),
        ("style", 8),
        ("gender", 5),
        ("season", 3),
    ]

    for field, points in weights:
        expected = normalize(attributes.get(field))
        actual = normalize(product_data.get(field))

        if expected and actual == expected:
            score += points

    return score


def retrieve_similar_products(attributes, top_k=TOP_K, min_score=MIN_SIMILARITY_SCORE):
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(f"Database not found at: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    products = cursor.execute("SELECT * FROM products").fetchall()

    conn.close()

    scored = []

    for product in products:
        score = similarity_score(product, attributes)

        if score >= min_score:
            product_data = product_to_dict(product)
            product_data["match_score"] = score
            scored.append(product_data)

    return sorted(scored, key=lambda item: item["match_score"], reverse=True)[:top_k]


def query_one(cursor, query, params):
    return cursor.execute(query, params).fetchone()


def analyze_past_behavior(similar_products):
    product_ids = [product["id"] for product in similar_products]

    if not product_ids:
        return None

    placeholders = ", ".join("?" for _ in product_ids)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    totals = query_one(
        cursor,
        f"""
        SELECT
            COALESCE(SUM(quantity_sold), 0),
            COALESCE(SUM(revenue), 0),
            COALESCE(AVG(selling_price), 0),
            COALESCE(MAX(selling_price), 0)
        FROM sales
        WHERE product_id IN ({placeholders})
        """,
        product_ids,
    )

    best_month = query_one(
        cursor,
        f"""
        SELECT strftime('%Y-%m', sale_date) AS month, SUM(quantity_sold) AS units
        FROM sales
        WHERE product_id IN ({placeholders})
        GROUP BY month
        ORDER BY units DESC
        LIMIT 1
        """,
        product_ids,
    )

    top_product = query_one(
        cursor,
        f"""
        SELECT p.id, p.name, p.sub_category, SUM(s.quantity_sold), SUM(s.revenue)
        FROM sales s
        JOIN products p ON p.id = s.product_id
        WHERE s.product_id IN ({placeholders})
        GROUP BY p.id
        ORDER BY SUM(s.quantity_sold) DESC
        LIMIT 1
        """,
        product_ids,
    )

    highest_view_product = query_one(
        cursor,
        f"""
        SELECT p.id, p.name, SUM(v.view_count)
        FROM product_views v
        JOIN products p ON p.id = v.product_id
        WHERE v.product_id IN ({placeholders})
        GROUP BY p.id
        ORDER BY SUM(v.view_count) DESC
        LIMIT 1
        """,
        product_ids,
    )

    view_totals = query_one(
        cursor,
        f"""
        SELECT COALESCE(AVG(view_count), 0), COALESCE(SUM(view_count), 0)
        FROM product_views
        WHERE product_id IN ({placeholders})
        """,
        product_ids,
    )

    monthly_sales = cursor.execute(
        f"""
        SELECT strftime('%Y-%m', sale_date), SUM(quantity_sold)
        FROM sales
        WHERE product_id IN ({placeholders})
        GROUP BY strftime('%Y-%m', sale_date)
        ORDER BY strftime('%Y-%m', sale_date)
        """,
        product_ids,
    ).fetchall()

    monthly_revenue = cursor.execute(
        f"""
        SELECT strftime('%Y-%m', sale_date), ROUND(SUM(revenue), 2)
        FROM sales
        WHERE product_id IN ({placeholders})
        GROUP BY strftime('%Y-%m', sale_date)
        ORDER BY strftime('%Y-%m', sale_date)
        """,
        product_ids,
    ).fetchall()

    top_products_by_sales = cursor.execute(
        f"""
        SELECT p.name, SUM(s.quantity_sold)
        FROM sales s
        JOIN products p ON p.id = s.product_id
        WHERE s.product_id IN ({placeholders})
        GROUP BY p.id
        ORDER BY SUM(s.quantity_sold) DESC
        LIMIT 6
        """,
        product_ids,
    ).fetchall()

    top_products_by_views = cursor.execute(
        f"""
        SELECT p.name, SUM(v.view_count)
        FROM product_views v
        JOIN products p ON p.id = v.product_id
        WHERE v.product_id IN ({placeholders})
        GROUP BY p.id
        ORDER BY SUM(v.view_count) DESC
        LIMIT 6
        """,
        product_ids,
    ).fetchall()

    price_performance = cursor.execute(
        f"""
        SELECT ROUND(selling_price, 0), SUM(quantity_sold)
        FROM sales
        WHERE product_id IN ({placeholders})
        GROUP BY ROUND(selling_price, 0)
        ORDER BY ROUND(selling_price, 0)
        """,
        product_ids,
    ).fetchall()

    now = datetime.now(timezone.utc)
    recent_start = (now - timedelta(days=30)).isoformat()
    previous_start = (now - timedelta(days=60)).isoformat()

    recent_units = query_one(
        cursor,
        f"""
        SELECT COALESCE(SUM(quantity_sold), 0)
        FROM sales
        WHERE product_id IN ({placeholders}) AND sale_date >= ?
        """,
        product_ids + [recent_start],
    )[0]

    previous_units = query_one(
        cursor,
        f"""
        SELECT COALESCE(SUM(quantity_sold), 0)
        FROM sales
        WHERE product_id IN ({placeholders}) AND sale_date >= ? AND sale_date < ?
        """,
        product_ids + [previous_start, recent_start],
    )[0]

    stock = query_one(
        cursor,
        f"""
        SELECT COALESCE(SUM(stock_quantity), 0), COALESCE(AVG(stock_quantity), 0)
        FROM products
        WHERE id IN ({placeholders})
        """,
        product_ids,
    )

    conn.close()

    if recent_units > previous_units * 1.15:
        demand_trend = "Increasing"
    elif recent_units < previous_units * 0.85:
        demand_trend = "Decreasing"
    else:
        demand_trend = "Stable"

    average_stock = round(float(stock[1] or 0), 2)

    if average_stock <= 25:
        stock_status = "Low stock"
    elif average_stock >= 100:
        stock_status = "High stock"
    else:
        stock_status = "Healthy stock"

    return {
        "summary": "Internal evidence from sales and view history of similar products.",
        "similar_product_count": len(product_ids),
        "total_units_sold": int(totals[0] or 0),
        "total_revenue": round(float(totals[1] or 0), 2),
        "average_selling_price": round(float(totals[2] or 0), 2),
        "maximum_selling_price": round(float(totals[3] or 0), 2),
        "best_sales_month": {
            "month": best_month[0],
            "units_sold": int(best_month[1]),
        } if best_month else None,
        "top_selling_product": {
            "id": top_product[0],
            "name": top_product[1],
            "sub_category": top_product[2],
            "units_sold": int(top_product[3]),
            "revenue": round(float(top_product[4]), 2),
        } if top_product else None,
        "highest_view_product": {
            "id": highest_view_product[0],
            "name": highest_view_product[1],
            "views": int(highest_view_product[2]),
        } if highest_view_product else None,
        "average_views": round(float(view_totals[0] or 0), 2),
        "total_views": int(view_totals[1] or 0),
        "recent_30_day_units": int(recent_units or 0),
        "previous_30_day_units": int(previous_units or 0),
        "demand_trend": demand_trend,
        "total_stock": int(stock[0] or 0),
        "average_stock": average_stock,
        "stock_status": stock_status,
        "charts": {
            "monthly_sales": [
                {"month": row[0], "units_sold": int(row[1] or 0)}
                for row in monthly_sales
            ],
            "monthly_revenue": [
                {"month": row[0], "revenue": round(float(row[1] or 0), 2)}
                for row in monthly_revenue
            ],
            "top_products_by_sales": [
                {"name": row[0], "units_sold": int(row[1] or 0)}
                for row in top_products_by_sales
            ],
            "top_products_by_views": [
                {"name": row[0], "views": int(row[1] or 0)}
                for row in top_products_by_views
            ],
            "price_performance": [
                {
                    "selling_price": round(float(row[0] or 0), 2),
                    "units_sold": int(row[1] or 0),
                }
                for row in price_performance
            ],
        },
    }


def build_market_research_query(attributes):
    keywords = attributes.get("keywords") or []

    parts = [
        attributes.get("color"),
        attributes.get("fit"),
        attributes.get("fabric"),
        attributes.get("sub_category"),
        attributes.get("style"),
        attributes.get("gender"),
        " ".join(keywords[:4]),
        "fashion market trend demand pricing India 2026",
    ]

    return " ".join(str(part) for part in parts if part)


def do_web_market_research(attributes):
    query = build_market_research_query(attributes)

    research = {
        "summary": "Tavily web market research was used to understand current product market signals.",
        "query": query,
        "source": "Tavily Search API",
        "answer": None,
        "results": [],
        "market_graph": [],
        "status": "not_started",
    }

    try:
        payload = {
            "query": query,
            "topic": "general",
            "search_depth": "basic",
            "max_results": WEB_RESULT_LIMIT,
            "include_answer": "advanced",
            "include_raw_content": False,
            "country": "india",
        }

        request = urllib.request.Request(
            "https://api.tavily.com/search",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {get_tavily_api_key()}",
                "Content-Type": "application/json",
                "User-Agent": "AI-Fashion-Marketing-Agent/1.0",
            },
            method="POST",
        )

        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))

        research["answer"] = data.get("answer")

        for item in data.get("results", []):
            research["results"].append(
                {
                    "title": item.get("title"),
                    "snippet": item.get("content"),
                    "url": item.get("url"),
                    "score": item.get("score"),
                }
            )

        research["market_graph"] = [
            {
                "label": item.get("title", f"Source {index + 1}")[:35],
                "score": round(float(item.get("score") or 0) * 100, 2),
            }
            for index, item in enumerate(data.get("results", []))
        ]

        research["status"] = "results_found" if research["results"] else "no_results"

    except Exception as error:
        research["status"] = "failed"
        research["error"] = str(error)

    return research


def generate_llm_advice(
    attributes,
    similar_products,
    past_behavior,
    market_research,
    evidence_type,
):
    compact_products = [
        {
            "id": product["id"],
            "name": product["name"],
            "match_score": product["match_score"],
            "sub_category": product["sub_category"],
            "color": product["color"],
            "fit": product["fit"],
            "style": product["style"],
            "fabric": product["fabric"],
            "gender": product["gender"],
            "season": product["season"],
            "price": product["price"],
            "stock_quantity": product["stock_quantity"],
        }
        for product in similar_products
    ]

    prompt = f"""
You are an AI Fashion Marketing Agent for new product launch decisions.

The user uploaded a new clothing image.
A vision model extracted product attributes.
The system searched internal database for similar products.
The system also performed Tavily web market research.

Decision rules:
- If similar products were found, use internal sales behavior as the main evidence.
- Even when internal similar products exist, also use Tavily market research to understand current market demand, trend signals, pricing, and promotion opportunities.
- If no strong similar products were found, use Tavily market research as the main evidence.
- Compare internal behavior with external market signals.
- If Tavily fails, rely on internal data and clearly mention that external evidence is weak.
- Keep the advice practical for a fashion business owner.

Return ONLY valid JSON with this schema:
{{
  "product_type": "...",
  "evidence_used": "internal_past_behavior_with_web_research/web_market_research",
  "launch_decision": "...",
  "recommended_price": 0,
  "target_audience": "...",
  "best_time_or_season": "...",
  "marketing_angle": "...",
  "past_or_market_behavior_summary": "...",
  "market_research_summary": "...",
  "risk_level": "Low/Medium/High",
  "reasoning": "..."
}}

Image attributes:
{json.dumps(attributes, indent=2)}

Similar products:
{json.dumps(compact_products, indent=2)}

Internal past behavior:
{json.dumps(past_behavior, indent=2)}

Tavily web market research:
{json.dumps(market_research, indent=2)}

Evidence selected by graph:
{evidence_type}
"""

    response = get_groq_client().chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.35,
    )

    return parse_json_response(response.choices[0].message.content)


def extract_attributes_node(state: AgentState) -> AgentState:
    fabric = state["fabric"]

    if fabric not in ALLOWED_FABRICS:
        raise ValueError(
            f"Invalid fabric: {fabric}. Allowed: {', '.join(sorted(ALLOWED_FABRICS))}"
        )

    attributes = extract_image_attributes(state["image_path"])
    attributes["fabric"] = fabric

    return {"attributes": attributes}


def retrieve_similar_products_node(state: AgentState) -> AgentState:
    print("\n[2/5] Retrieving similar products from database")

    similar_products = retrieve_similar_products(state["attributes"])

    print(f"Strong similar products found: {len(similar_products)}")

    return {"similar_products": similar_products}


def route_by_similarity(state: AgentState) -> str:
    if state.get("similar_products"):
        return "analyze_past_behavior"

    return "web_market_research"


def analyze_past_behavior_node(state: AgentState) -> AgentState:
    print("\n[3/5] Similar products found")
    print("Analyzing internal sales behavior + Tavily market research")

    past_behavior = analyze_past_behavior(state["similar_products"])
    market_research = do_web_market_research(state["attributes"])

    return {
        "evidence_type": "internal_past_behavior_with_web_research",
        "past_behavior": past_behavior,
        "market_research": market_research,
    }


def web_market_research_node(state: AgentState) -> AgentState:
    print("\n[3/5] No strong similar products found")
    print("Doing Tavily web market research")

    market_research = do_web_market_research(state["attributes"])

    return {
        "evidence_type": "web_market_research",
        "past_behavior": None,
        "market_research": market_research,
    }


def generate_advice_node(state: AgentState) -> AgentState:
    print("\n[4/5] Generating LLM marketing advice")

    advice = generate_llm_advice(
        attributes=state["attributes"],
        similar_products=state.get("similar_products", []),
        past_behavior=state.get("past_behavior"),
        market_research=state.get("market_research"),
        evidence_type=state["evidence_type"],
    )

    return {"advice": advice}


def build_new_product_agent():
    graph = StateGraph(AgentState)

    graph.add_node("extract_attributes", extract_attributes_node)
    graph.add_node("retrieve_similar_products", retrieve_similar_products_node)
    graph.add_node("analyze_past_behavior", analyze_past_behavior_node)
    graph.add_node("web_market_research", web_market_research_node)
    graph.add_node("generate_advice", generate_advice_node)

    graph.add_edge(START, "extract_attributes")
    graph.add_edge("extract_attributes", "retrieve_similar_products")

    graph.add_conditional_edges(
        "retrieve_similar_products",
        route_by_similarity,
        {
            "analyze_past_behavior": "analyze_past_behavior",
            "web_market_research": "web_market_research",
        },
    )

    graph.add_edge("analyze_past_behavior", "generate_advice")
    graph.add_edge("web_market_research", "generate_advice")
    graph.add_edge("generate_advice", END)

    return graph.compile()


def run_pipeline(image_path, fabric):
    agent = build_new_product_agent()

    initial_state = {
        "image_path": image_path,
        "fabric": fabric,
    }

    final_state = agent.invoke(initial_state)

    print("\n[5/5] Agent finished")

    return final_state


if __name__ == "__main__":
    result = run_pipeline(
        image_path="sample.webp",
        fabric="Cotton",
    )

    print(json.dumps(result, indent=4))