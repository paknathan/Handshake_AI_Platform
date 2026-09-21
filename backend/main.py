"""
FastAPI entry point for the Handshake Lab 1 backend (Pair 05).

Week 1 scope: health-check route only. Real endpoints (auth, profiles,
jobs, applications, events, assistant) are added starting Week 2 per
the Part A / Part B requirements.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Handshake Lab 1 — Pair 05")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:9051"],  # frontend dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {"status": "ok", "pair": "05"}
