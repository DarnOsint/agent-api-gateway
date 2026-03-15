# Agent API Gateway

An API gateway designed for AI agent services — handles authentication, rate limiting, and intelligent routing.

## 💖 Support This Project — Donations Keep It Free!

If you find this project useful, please consider supporting its development:

- **BTC**: `bc1pzwa89e05x3ym25729tdduc0t77ktpe2xf24mwlw6ryamx3dz6v9q478eul`
- **SOL**: `DScse4Skd1JpW3sc7RrdMeJdZVkUpXw6X98B28Uv9Gmp`

---

## Features

- **Authentication** — API key creation, validation, and revocation
- **Rate Limiting** — Sliding window rate limiter with configurable limits
- **Request Routing** — Pattern-based routing with wildcard and parameter support
- **Cost Tracking** — Track costs per agent, per model, with budget enforcement
- **Usage Analytics** — Requests per hour, top agents/models, error rates, latency percentiles
- **Request Logging** — Full request/response logging with export capabilities

## Quick Start

```bash
pip install -r requirements.txt
```

```python
from agent_api_gateway import APIGateway

gateway = APIGateway(host="0.0.0.0", port=8080)

gateway.register_route("/v1/chat", handler=my_chat_handler)
gateway.start()
```

## Architecture

```
Client Request
    │
    ▼
┌──────────────┐
│  AuthManager │  ← API key validation
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ RateLimiter  │  ← Sliding window check
└──────┬───────┘
       │
       ▼
┌──────────────┐
│RequestRouter │  ← Route matching & forwarding
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ CostTracker  │  ← Usage cost recording
└──────┬───────┘
       │
       ▼
┌──────────────────┐
│ UsageAnalytics   │  ← Metrics & percentiles
└──────────────────┘
```

## Examples

- [`examples/basic_gateway.py`](examples/basic_gateway.py) — Minimal gateway setup
- [`examples/rate_limited_api.py`](examples/rate_limited_api.py) — Gateway with rate limiting and auth

## License

MIT License — see [LICENSE](LICENSE) for details.
