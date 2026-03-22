from __future__ import annotations

from contextlib import suppress

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, ORJSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.database import init_db
from app.service import AnalyticsService
from app.settings import BASE_DIR, get_settings
from scripts.data_injector import inject_data
from scripts.seed_demo import seed_demo


settings = get_settings()
service = AnalyticsService()
templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
scheduler = BackgroundScheduler(daemon=True)

app = FastAPI(title="Agentic Analytics Watchtower", default_response_class=ORJSONResponse)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")


class DecisionRequest(BaseModel):
    actor: str = "demo.operator"
    notes: str = ""


class InjectRequest(BaseModel):
    days: int = 7
    apply_approved_actions: bool = True


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    if settings.auto_refresh_seconds > 0 and not scheduler.running:
        scheduler.add_job(service.refresh_insights, "interval", seconds=settings.auto_refresh_seconds, id="monitor", replace_existing=True)
        scheduler.start()


@app.on_event("shutdown")
def on_shutdown() -> None:
    with suppress(Exception):
        scheduler.shutdown(wait=False)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/api/dashboard")
def dashboard(selected_insight_id: int | None = None):
    return service.dashboard_payload(selected_insight_id=selected_insight_id)


@app.post("/api/refresh")
def refresh():
    return service.refresh_insights()


@app.post("/api/recommendations/{recommendation_id}/approve")
def approve(recommendation_id: int, payload: DecisionRequest):
    try:
        return service.approve_recommendation(recommendation_id, actor=payload.actor, notes=payload.notes)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/recommendations/{recommendation_id}/decline")
def decline(recommendation_id: int, payload: DecisionRequest):
    try:
        return service.decline_recommendation(recommendation_id, actor=payload.actor, notes=payload.notes)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/inject")
def inject(payload: InjectRequest):
    return inject_data(days=payload.days, apply_approved_actions=payload.apply_approved_actions)


@app.post("/api/reset")
def reset_demo():
    return seed_demo(reset=True)
