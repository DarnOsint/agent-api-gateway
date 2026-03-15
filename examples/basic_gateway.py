"""Basic gateway example — minimal setup with a local handler."""

import asyncio

from agent_api_gateway import APIGateway


def echo_handler(path: str, params: dict, method: str, headers: dict, body):
    """Simple echo handler that returns the request details."""
    return {
        "message": "Hello from the gateway!",
        "path": path,
        "params": params,
        "method": method,
        "body": body,
    }


async def main():
    # Create gateway
    gateway = APIGateway(host="0.0.0.0", port=8080)

    # Register routes
    gateway.register_route("/v1/echo", handler=echo_handler, methods=["GET", "POST"])
    gateway.register_route(
        "/v1/agents/{agent_id}/chat", handler=echo_handler, methods=["POST"]
    )

    # Create an API key
    key_id, raw_key = gateway.auth.create_api_key(
        name="demo-key", scopes=["*"]
    )
    print(f"Created API key: {raw_key}")

    # Start gateway
    gateway.start()

    # Simulate a request
    response = await gateway.handle_request(
        path="/v1/echo",
        method="POST",
        body={"prompt": "Hello, world!"},
        api_key=raw_key,
    )
    print(f"Response: {response}")

    # Check analytics
    print(f"Error rate: {gateway.analytics.error_rate()}")
    print(f"Logs: {gateway.logger.get_logs(limit=5)}")

    gateway.stop()


if __name__ == "__main__":
    asyncio.run(main())
