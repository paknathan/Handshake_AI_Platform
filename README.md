# Handshake Lab 1 — Pair 05

Distributed Systems for Data Engineering — Lab 1: Handshake-style recruiting
platform (React + FastAPI + MySQL) plus a hand-built AI assistant agent loop.

## Pair parameters

| Parameter | Value |
|---|---|
| PAIR | 05 |
| PORT_BASE | 9050 (9000 + 05 × 10) |
| Database prefix | p05 |
| SEED | 5 |
| CITY_SET | San Jose, Santa Clara, Palo Alto |

## Port allocation

The lab spec only defines PORT_BASE; the split below across services is
this repo's own convention, not something the assignment specifies.

| Service | Port |
|---|---|
| FastAPI backend | 9050 (PORT_BASE) |
| React frontend (Vite dev server) | 9051 |
| MySQL | 9052 → container's 3306 |

## Status: Week 1 (setup only)

This is the Week 1 scaffold: repo structure, an empty-but-working DB
connection, and a model client stub. There are no real endpoints, tables,
or UI pages yet — those start Week 2 per the Part A feature list.

## Setup

1. Copy `.env.example` to `.env` and adjust values if needed.
2. `docker compose up -d` — starts MySQL on port 9052.
3. Backend:
   ```
   cd backend
   pip install -r requirements.txt
   uvicorn main:app --reload --port 9050
   ```
   Check it's up: `http://localhost:9050/health`
4. Frontend:
   ```
   cd frontend
   npm install
   npm run dev
   ```
   Opens on `http://localhost:9051`
5. Ollama: make sure `ollama serve` is running and you've pulled a model,
   e.g. `ollama pull qwen3:8b`.

## Team

Both partners commit directly to this repo. Tag `lab1` at submission time.
