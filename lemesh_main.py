from fastapi import FastAPI

app = FastAPI(
    title="AI Medical Triage API",
    description="Phi-3 powered patient interview system",
    version="1.0.0"
)

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "AI Medical Triage",
        "model": "Phi-3 Mini"
    }

@app.get("/")
async def root():
    return {"message": "Welcome to AI Medical Triage API"}