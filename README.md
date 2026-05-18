# DCPR 2034 Regulation Agent

AI-powered agent that determines which Mumbai DCPR 2034 regulations apply to a given property. Analyses property details through a 3-layer framework (Site Checks, FSI Regulations, Building Design) and identifies the correct Reg 33 redevelopment clause.

## Setup

```bash
pip install -r requirements.txt
```

Create a `.env` file:

```
OPENAI_API_KEY=sk-...
```

## Run

```bash
uvicorn app.main:app --port 4000
```

Open http://localhost:4000 for the web frontend.

## Deploy

1. Push to GitHub
2. Connect the repo to [Render](https://render.com)
3. Render will use `render.yaml` for configuration
4. Set `OPENAI_API_KEY` in the Render dashboard environment variables

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Web frontend |
| POST | `/api/analyze` | Full 3-layer regulation analysis |
| POST | `/api/regulations` | Simplified list of applicable regulations |
| GET | `/api/fields` | Schema of accepted input fields |
| GET | `/health` | Health check |
