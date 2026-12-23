
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database.database import Base, engine
from app.database import models

from app.api.users import router as user_router
from app.api.stargazing import router as stargazing_router


# ============================================================
# APPLICATION LIFESPAN
# ============================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables for models that are not yet present.
    # Existing tables and records are not deleted.
    Base.metadata.create_all(bind=engine)

    yield

    # Add shutdown cleanup here if required.


# ============================================================
# FASTAPI APPLICATION
# ============================================================
app = FastAPI(
    title="AstroVerse AI API",
    description="Backend API for AstroVerse AI Research Project",
    version="1.0.0",
    lifespan=lifespan,
)


# ============================================================
# CORS
# ============================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://astro-verse-ai-ten.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# HOME API
# ============================================================
@app.get("/")
def home():
    return {
        "project": "AstroVerse AI",
        "message": "Welcome to AstroVerse AI Backend 🚀",
        "version": "1.0.0",
        "status": "Running Successfully",
    }


# ============================================================
# USER APIs
# ============================================================
app.include_router(user_router)


# ============================================================
# STARGAZING APIs
# ============================================================
app.include_router(stargazing_router)