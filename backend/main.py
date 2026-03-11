import os
import sentry_sdk
from prometheus_fastapi_instrumentator import Instrumentator
from fastapi import FastAPI
from app.routers import auth_router, video_router, job_router, analytics_router

from fastapi.middleware.cors import CORSMiddleware
from app import models, database

sentry_sdk.init(
    dsn=os.getenv("SENTRY_DSN", ""),
    traces_sample_rate=1.0,
    profiles_sample_rate=1.0,
)

app = FastAPI(title="AI Traffic Monitoring API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "http://localhost:3002"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

models.Base.metadata.create_all(bind=database.engine)

app.include_router(auth_router.router)
app.include_router(video_router.router)
app.include_router(job_router.router)
app.include_router(analytics_router.router)

Instrumentator().instrument(app).expose(app)

@app.get("/")
def read_root():
    return {"message": "Traffic AI System API is running"}
