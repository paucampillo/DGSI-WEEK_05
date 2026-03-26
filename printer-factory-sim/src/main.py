"""
3D Printer Production Simulator - Main FastAPI Application

This module initializes the FastAPI application, configures middleware,
and defines core API routes including health checks and simulation control.
"""

import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel


# ============================================================================
# Configuration
# ============================================================================

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/simulator.db")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")


# ============================================================================
# Pydantic Models (Request/Response Schemas)
# ============================================================================

class HealthResponse(BaseModel):
    status: str
    environment: str
    database: str


class SimulationState(BaseModel):
    current_day: int
    capacity_per_day: int
    is_paused: bool
    pending_orders_count: int
    production_queue_count: int


# ============================================================================
# Application Lifespan
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    print(f"Starting 3D Printer Production Simulator ({ENVIRONMENT})")
    os.makedirs("data", exist_ok=True)
    yield
    print("Shutting down simulator")


# ============================================================================
# API Routers
# ============================================================================

info_router = APIRouter(prefix="/info", tags=["info"])

@info_router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint for Docker container monitoring."""
    return HealthResponse(
        status="healthy",
        environment=ENVIRONMENT,
        database=DATABASE_URL
    )

@info_router.get("/")
async def root():
    """API root endpoint with documentation link."""
    return {
        "message": "3D Printer Production Simulator API",
        "docs": "/docs",
        "version": "1.0.0"
    }


sim_router = APIRouter(prefix="/simulation", tags=["simulation"])

_sim_state = {
    "current_day": 1,
    "capacity_per_day": 10,
    "is_paused": False,
}

@sim_router.get("/state", response_model=SimulationState)
async def get_simulation_state():
    """Get current simulation state and dashboard summary."""
    return SimulationState(
        current_day=_sim_state["current_day"],
        capacity_per_day=_sim_state["capacity_per_day"],
        is_paused=_sim_state["is_paused"],
        pending_orders_count=0,
        production_queue_count=0
    )

@sim_router.post("/advance")
async def advance_day():
    """Advance simulation by one day. Runs the 5-step daily cycle."""
    if _sim_state["is_paused"]:
        return {"success": False, "new_day": _sim_state["current_day"]}
    
    _sim_state["current_day"] += 1
    return {"success": True, "new_day": _sim_state["current_day"]}

@sim_router.post("/reset")
async def reset_simulation():
    """Reset simulation to Day 1."""
    _sim_state["current_day"] = 1
    return {"success": True, "message": "Simulation reset to Day 1"}


# ============================================================================
# FastAPI Application Initialization
# ============================================================================

def create_app() -> FastAPI:
    """Factory function to create and configure FastAPI app."""
    app = FastAPI(
        title="3D Printer Production Simulator",
        description="Day-stepped factory simulation for 3D printer manufacturing",
        version="1.0.0",
        lifespan=lifespan
    )
    
    app.include_router(info_router)
    app.include_router(sim_router)
    
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
