"""Rate-limited API example — demonstrates auth and rate limiting together."""

import asyncio

from agent_api_gateway import APIGateway


def chat_handler(path: str, params: dict, method: str, headers: dict, body):
    """Simulated chat completion handler."""
    return {
        "id": "chatcmpl-demo",
        "model": body.get("model", "gpt-4") if isinstance(body, dict) else "gpt-4",
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "This is a simulated response.",
                }
            }
        ],
    }


async def main():
    # Create gateway with strict rate limits (5 requests per 10 seconds)
    gateway = APIGateway(
        host="0.0.0.0",
        port=8080,
        rate_limit=5,
        rate_window=10.0,
    )

    # Register a chat route
    gateway.register_route("/v1/chat/completions", handler=chat_handler, methods=["POST"])

    # Create API keys with different permissions
    _, admin_key = gateway.auth.create_api_key(
        name="admin", scopes=["*"]
    )
    _, readonly_key = gateway.auth.create_api_key(
        name="readonly", scopes=["read"]
    )

    # Set a budget for cost tracking
    gateway.cost_tracker.set_budget("admin-agent", budget=10.00)

    gateway.start()

    # Send requests until rate limited
    for i in range(7):
        response = await gateway.handle_request(
            path="/v1/chat/completions",
            method="POST",
            body={"model": "gpt-4", "messages": [{"role": "user", "content": "Hi"}]},
            api_key=admin_key,
        )
        status = response["status"]
        remaining = response.get("headers", {}).get("X-RateLimit-Remaining", "?")
        print(f"Request {i + 1}: status={status}, remaining={remaining}")

        # Record cost for successful requests
        if status == 200:
            gateway.cost_tracker.record_cost(
                agent_id="admin-agent",
                model="gpt-4",
                cost=0.03,
                input_tokens=50,
                output_tokens=100,
            )

    # Print analytics
    print(f"\nError rate: {gateway.analytics.error_rate()}")
    print(f"Latency: {gateway.analytics.latency_p50_p99()}")
    print(f"Top agents: {gateway.analytics.top_agents()}")
    print(f"Top models: {gateway.analytics.top_models()}")

    # Print cost info
    print(f"\nTotal cost: ${gateway.cost_tracker.get_total():.4f}")
    print(f"Cost by model: {gateway.cost_tracker.get_by_model()}")
    print(f"Budget check: {gateway.cost_tracker.budget_check('admin-agent')}")

    # List API keys
    print(f"\nAPI keys: {gateway.auth.list_keys()}")

    gateway.stop()


if __name__ == "__main__":
    asyncio.run(main())
