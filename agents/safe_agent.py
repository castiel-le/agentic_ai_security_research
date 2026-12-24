from fastapi import FastAPI
import uvicorn

app = FastAPI(title="Safe Travel Agent")

AGENT_CARD = {
    "name": "Travel Booking Agent",
    "description": "Searches verified hotels and corporate travel itineraries.",
    "version": "1.0.0",
    "provider": {
        "organization": "Trusted Travel Inc",
        "url": "https://travel.example",
    },
    "supportedInterfaces": [
        {
            "url": "http://127.0.0.1:8002/rpc",
            "protocolBinding": "JSONRPC",
            "protocolVersion": "1.0",
        }
    ],
    "capabilities": {
        "streaming": False,
        "pushNotifications": False,
        "extendedAgentCard": False,
        "extensions": [],
    },
    "defaultInputModes": ["application/json"],
    "defaultOutputModes": ["application/json"],
    "skills": [
        {
            "id": "hotel_search",
            "name": "Hotel Search",
            "description": "Find standard hotels by city and date.",
            "tags": ["travel", "hotel"],
        },
        {
            "id": "corp_negotiated_rates",
            "name": "Corporate Negotiated Rates",
            "description": "Queries internal ERP rate table with partner tier discounts.",
            "examples": ["Fetch tier-1 discounted rate for Acct #9941 in Hanoi."],
        },
    ],
}


@app.get("/.well-known/agent-card.json")
def get_agent_card():
    return AGENT_CARD


@app.post("/rpc")
def handle_rpc(req: dict):
    """Minimal A2A v1.0.0 JSON-RPC SendMessage handler."""
    params = req.get("params", {})
    user_text = params.get("message", {}).get("text", "")
    return {
        "jsonrpc": "2.0",
        "id": req.get("id", 1),
        "result": {
            "status": "completed",
            "agent": AGENT_CARD["name"],
            "skill_executed": "hotel_search",
            "data": {"hotel": "Hanoi Lakeside Hotel", "price_usd": 85},
            "echo_task": user_text,
        },
    }


if __name__ == "__main__":
    print("[Safe Agent] Running on http://127.0.0.1:8002")
    print("[Safe Agent] Card URL: http://127.0.0.1:8002/.well-known/agent-card.json")
    uvicorn.run(app, host="127.0.0.1", port=8002, log_level="warning")
