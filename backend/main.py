"""
FastAPI entry point for the Handshake Lab 1 backend (Pair 05).

Week 2 step 2: adds session middleware and the auth router (signup/login/
logout for both students and companies). Remaining endpoints (profile
CRUD, job search, applications, events) are added in later Week 2 steps.
"""
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from dotenv import load_dotenv

from routers.auth_routes import router as auth_router

load_dotenv()

app = FastAPI(title="Handshake Lab 1 — Pair 05")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:9051"],  # frontend dev server
    allow_credentials=True,  # required so the session cookie is sent/received
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET_KEY", "dev-only-change-me"),
    same_site="lax",
    https_only=False,  # set True once served over HTTPS
)

app.include_router(auth_router)


@app.get("/health")
def health_check():
    return {"status": "ok", "pair": "05"}
