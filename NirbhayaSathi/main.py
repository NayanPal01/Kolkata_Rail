from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

try:
    from .fir_endpoint import router as fir_router
except ImportError:
    from fir_endpoint import router as fir_router



app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include all endpoints
app.include_router(fir_router)

# Serve generated FIR PDFs as static files
firs_dir = os.path.join(os.path.dirname(__file__), "generated_firs")
os.makedirs(firs_dir, exist_ok=True)
app.mount("/static/firs", StaticFiles(directory=firs_dir), name="generated_firs")

@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "NischaySathi",
        "version": "2.1",
        "endpoints": {
            "core": ["/fir/start", "/fir/reply", "/fir/status", "/fir/download/{session_id}"],
            "ai": ["/ai/suggest-categories", "/ai/detect-train", "/fir/actions"],
            "resources": ["/resources", "/police-station", "/fir/summary"],
        },
    }

@app.get("/")
def root():
    return {    
        "name": "NischaySathi",
        "description": "Smart railway safety & complaint filing system for Kolkata suburban trains",
        "documentation": "/docs",
        "version": "2.1",
    }

