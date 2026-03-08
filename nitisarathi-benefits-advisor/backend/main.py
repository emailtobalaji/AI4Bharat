"""
NitiSarathi FastAPI Backend
Main application entry point with AWS Lambda handler support
"""
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

from backend.routers import auth, chat, schemes, voice, pipeline, documents
from backend.dependencies import init_aws_clients

# Lifespan context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize AWS clients on startup"""
    await init_aws_clients()
    yield
    # Cleanup on shutdown if needed

# FastAPI Application
app = FastAPI(
    title="NitiSarathi Benefits Advisor API",
    description="API for government benefits eligibility assessment and application roadmap",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json"
)

# CORS Configuration
origins = [
    "http://localhost:3000",
    "http://localhost:5173",
    "https://nitisarathi.in",
    "https://*.cloudfront.net",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(chat.router, prefix="/api/chat", tags=["Chat"])
app.include_router(schemes.router, prefix="/api/schemes", tags=["Schemes"])
app.include_router(voice.router, prefix="/api/voice", tags=["Voice"])
app.include_router(pipeline.router, prefix="/api/pipeline", tags=["Pipeline"])
app.include_router(documents.router, prefix="/api/documents", tags=["Documents"])

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "nitisarathi-api",
        "version": "1.0.0"
    }

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "NitiSarathi Benefits Advisor API",
        "docs": "/api/docs"
    }

# AWS Lambda Handler (via Mangum)
handler = Mangum(app, lifespan="off")
