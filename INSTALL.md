# Installation Guide

## Prerequisites

- Python 3.10 or higher
- pip (Python package manager)

## Install from Source

```bash
git clone https://github.com/DarnOsint/agent-api-gateway.git
cd agent-api-gateway
```

### Create a virtual environment (recommended)

```bash
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\activate    # Windows
```

### Install dependencies

```bash
pip install -r requirements.txt
```

## Verify Installation

```bash
python -c "from agent_api_gateway import APIGateway; print('OK')"
```

## Run Examples

```bash
python examples/basic_gateway.py
python examples/rate_limited_api.py
```

## Development

Install dev dependencies:

```bash
pip install pytest ruff mypy
```

Run tests:

```bash
pytest
```

Run type checks:

```bash
mypy agent_api_gateway/
```
