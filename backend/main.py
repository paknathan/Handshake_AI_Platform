"""
FastAPI entry point for the Handshake Lab 1 backend (Pair 05).

Week 2 step 2: session middleware + auth router (signup/login/logout).
Week 2 step 3: student-side router (profile, job search, apply, events).
Company-side endpoints are added in a later step.
"""
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from dotenv import load_dotenv

from routers.auth_routes import router as auth_router
from routers.student_routes import router as student_router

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
app.include_router(student_router)


@app.get("/health")
def health_check():
    return {"status": "ok", "pair": "05"}
