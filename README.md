# Globalization Ops Agent

An AI agent built with the Anthropic Python SDK. It routes each question to a skill
(`incident_rca` or `translation_manager`), then uses only that skill's tools on a PostgreSQL database.
Tools that change data ask for confirmation first.

## Setup

Requirements: Python 3.10+, Docker Desktop, an [Anthropic API key](https://platform.claude.com).

```powershell
docker compose up -d                 # start PostgreSQL on localhost:5433
python -m venv .venv
.venv\Scripts\activate               # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
$env:ANTHROPIC_API_KEY = "sk-ant-..."   # macOS/Linux: export ANTHROPIC_API_KEY=sk-ant-...
```

## Usage

```powershell
python -m agent                      # interactive chat, type exit to quit
python -m agent "Why is the invoice date wrong for German customers?"
python -m pytest                     # tests (no API key needed, resets the demo data)
```

Example questions:
- `Why is the invoice date wrong for German customers?`
- `The French checkout button has no label, add "Payer maintenant"` (asks `Allow? [y/N]` before saving)

View the data:
```powershell
docker compose exec postgres psql -U agent -d globalization -c "SELECT * FROM translations"
```

Reset the demo data: `docker compose down -v`, then `docker compose up -d`.
