"""FastAPI + WebSocket сервер для SECTOR ZERO v3.0 (каталог 1000 рецептов + скачивание логов ошибок и диалогов)."""
from __future__ import annotations

import csv
import io

import asyncio
from contextlib import asynccontextmanager
from typing import Any, Dict, Set

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from config import (
    DB_PATH,
    DEFAULT_DEEP_MODEL,
    DEFAULT_FAST_MODEL,
    OLLAMA_BASE_URL,
    STATIC_DIR,
)
from crafting_catalog import CATEGORIES, CATEGORIES_EN, CRAFTING_CATALOG
from engine import SectorZeroEngine
from i18n import get_lang, set_lang
from llm_brain import LLMBrain
from logger_io import DIALOGS_LOG_PATH, ERRORS_LOG_PATH
from save_db import SaveDatabase

db = SaveDatabase(DB_PATH)
brain = LLMBrain(fast_model=DEFAULT_FAST_MODEL, deep_model=DEFAULT_DEEP_MODEL, base_url=OLLAMA_BASE_URL)
engine = SectorZeroEngine(db=db, brain=brain)
ws_clients: Set[WebSocket] = set()


async def broadcast(payload: Dict[str, Any]) -> None:
    if not ws_clients:
        return
    dead: Set[WebSocket] = set()
    for ws in list(ws_clients):
        try:
            await ws.send_json(payload)
        except Exception:
            dead.add(ws)
    ws_clients.difference_update(dead)


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine.set_broadcast_callback(broadcast)
    await brain.refresh_models()
    sim_task = asyncio.create_task(engine.run_forever())
    try:
        yield
    finally:
        engine.stop()
        sim_task.cancel()
        db.close()


app = FastAPI(title="SECTOR ZERO v3.0", lifespan=lifespan)


@app.middleware("http")
async def _no_cache_middleware(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    return response
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class SpeedReq(BaseModel):
    speed: float = 1.0
    paused: bool | None = None


class ModelReq(BaseModel):
    fast_model: str | None = None
    deep_model: str | None = None


class AirdropReq(BaseModel):
    poi_id: str = "poi_market"
    kind: str = "supplies"


class AirdropXYReq(BaseModel):
    x: float
    y: float
    kind: str = "materials"


class SetTraitReq(BaseModel):
    agent_id: str
    trait: str = "none"


class LawReq(BaseModel):
    law_id: str


class WhisperReq(BaseModel):
    agent_id: str
    text: str


class DoorReq(BaseModel):
    door_id: str


class LeakReq(BaseModel):
    room_id: str


class ProbeReq(BaseModel):
    question: str = "Что ты строишь и кому не доверяешь?"


class ForkReq(BaseModel):
    label: str = "Новая ветка"


class LoadReq(BaseModel):
    checkpoint_id: int


class StrangerResolveReq(BaseModel):
    accept: bool


@app.get("/")
async def index():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/state")
async def api_state():
    return engine.get_client_state(full=True)


@app.get("/api/catalog")
async def api_catalog(
    q: str = Query(default=""),
    category: str = Query(default=""),
    only_unlocked: bool = Query(default=False),
    limit: int = Query(default=60, ge=1, le=200),
):
    unlocked_any: set[str] = set()
    for a in engine.agents.values():
        unlocked_any.update(a.unlocked_recipes)

    ql = q.strip().lower()
    items = []
    for r in CRAFTING_CATALOG.values():
        is_open = r["id"] in unlocked_any
        if only_unlocked and not is_open:
            continue
        if category and r["category"] != category:
            continue
        use_en = get_lang() == "en"
        r_name = r.get("name_en", r["name"]) if use_en else r["name"]
        if ql and ql not in r["name"].lower() and ql not in r.get("name_en", "").lower() and ql not in r["id"].lower():
            continue
        items.append({**r, "name": r_name, "unlocked": is_open})
    use_en = get_lang() == "en"
    return {
        "total": len(CRAFTING_CATALOG),
        "unlocked_total": len(unlocked_any),
        "matched": len(items),
        "categories": [{"id": c[0], "name": CATEGORIES_EN.get(c[0], c[1]) if use_en else c[1], "icon": c[2]} for c in CATEGORIES],
        "items": items[:limit],
    }


@app.get("/api/logs/errors")
async def api_download_errors_log():
    if not ERRORS_LOG_PATH.exists():
        return PlainTextResponse("Файл лога ошибок пока пуст.", media_type="text/plain; charset=utf-8")
    return FileResponse(str(ERRORS_LOG_PATH), filename="errors.log", media_type="text/plain; charset=utf-8")


@app.get("/api/logs/dialogs")
async def api_download_dialogs_log():
    if not DIALOGS_LOG_PATH.exists():
        return PlainTextResponse("Файл лога диалогов пока пуст.", media_type="text/plain; charset=utf-8")
    return FileResponse(str(DIALOGS_LOG_PATH), filename="thoughts_and_dialogs.log", media_type="text/plain; charset=utf-8")


@app.get("/api/models")
async def api_models():
    models = await brain.refresh_models()
    return {
        "online": brain.ollama_online,
        "fast_model": brain.fast_model,
        "deep_model": brain.deep_model,
        "available_models": models,
        "last_error": brain.last_error,
    }


@app.post("/api/models")
async def api_set_models(req: ModelReq):
    if req.fast_model:
        brain.fast_model = req.fast_model.strip()
    if req.deep_model:
        brain.deep_model = req.deep_model.strip()
    engine._emit_event("system", "Система", "common", f"Модели обновлены: День={brain.fast_model}, Ночь={brain.deep_model}.")
    return {"ok": True, "fast_model": brain.fast_model, "deep_model": brain.deep_model}


@app.post("/api/control/speed")
async def api_speed(req: SpeedReq):
    engine.speed_mult = max(0.5, min(8.0, float(req.speed)))
    if req.paused is not None:
        engine.paused = bool(req.paused)
    return {"paused": engine.paused, "speed": engine.speed_mult}


@app.post("/api/control/toggle_pause")
async def api_toggle_pause():
    engine.paused = not engine.paused
    return {"paused": engine.paused}


@app.post("/api/control/reset")
async def api_reset():
    engine.init_new_world("1")
    return {"ok": True, "state": engine.get_client_state(full=True)}


@app.post("/api/god/storm")
async def api_god_storm():
    return {"message": engine.god_trigger_storm(45.0)}


@app.post("/api/god/blackout")
async def api_god_blackout():
    return {"message": engine.god_trigger_blackout(35.0)}


@app.post("/api/god/airdrop")
async def api_god_airdrop(req: AirdropReq):
    return {"message": engine.god_airdrop(req.poi_id, req.kind)}


@app.post("/api/god/airdrop_xy")
async def api_god_airdrop_xy(req: AirdropXYReq):
    return {"message": engine.god_airdrop_xy(req.x, req.y, req.kind)}


@app.post("/api/god/set_trait")
async def api_god_set_trait(req: SetTraitReq):
    return {"message": engine.god_set_trait(req.agent_id, req.trait)}


@app.post("/api/god/door")
async def api_god_door(req: DoorReq):
    return {"message": engine.god_toggle_jam_door(req.door_id)}


@app.post("/api/god/leak")
async def api_god_leak(req: LeakReq):
    return {"message": engine.god_radiation_leak(req.room_id)}


@app.post("/api/god/whisper")
async def api_god_whisper(req: WhisperReq):
    return {"message": engine.god_whisper(req.agent_id, req.text)}


@app.post("/api/god/council")
async def api_god_council():
    return {"message": engine.god_trigger_council()}


@app.post("/api/god/law")
async def api_god_law(req: LawReq):
    return {"message": engine.god_toggle_law(req.law_id)}


@app.post("/api/god/stranger")
async def api_god_stranger():
    return {"message": engine.god_spawn_stranger()}


@app.post("/api/god/stranger/resolve")
async def api_god_stranger_resolve(req: StrangerResolveReq):
    return {"message": engine.god_resolve_stranger(req.accept)}


@app.post("/api/god/probe")
async def api_god_probe(req: ProbeReq):
    results = await engine.god_probe_all(req.question)
    return {"results": results}


@app.post("/api/god/chronicle")
async def api_god_chronicle():
    text = await engine.god_generate_chronicle()
    return {"chronicle": text}


@app.get("/api/timelines")
async def api_timelines():
    return {
        "current": engine.timeline_id,
        "timelines": db.list_timelines(),
        "checkpoints": db.list_checkpoints(),
    }


@app.post("/api/timelines/save")
async def api_save_cp(req: ForkReq):
    cp_id = engine.save_checkpoint(req.label or f"Ручной сейв Д{engine.day}")
    return {"ok": True, "checkpoint_id": cp_id, "checkpoints": db.list_checkpoints()}


@app.post("/api/timelines/fork")
async def api_fork(req: ForkReq):
    res = engine.fork_timeline(req.label or "Ветка")
    return {"ok": True, **res, "timelines": db.list_timelines(), "checkpoints": db.list_checkpoints()}


@app.post("/api/timelines/load")
async def api_load(req: LoadReq):
    ok = engine.load_checkpoint(req.checkpoint_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Чекпоинт не найден")
    return {"ok": True, "state": engine.get_client_state(full=True)}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    ws_clients.add(ws)
    try:
        await ws.send_json(engine.get_client_state(full=True))
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_clients.discard(ws)
    except Exception:
        ws_clients.discard(ws)


class LangReq(BaseModel):
    lang: str = "ru"


@app.get("/api/lang")
async def api_get_lang():
    return {"lang": get_lang()}


@app.post("/api/lang")
async def api_set_lang(req: LangReq):
    chosen = set_lang(req.lang)
    engine.apply_language(chosen)
    full_state = engine.get_client_state(full=True)
    for ws in list(ws_clients):
        try:
            await ws.send_json(full_state)
        except Exception:
            ws_clients.discard(ws)
    return {"lang": chosen}


@app.get("/api/analytics/rumor_ecology")
async def api_rumor_ecology():
    return engine.db.get_rumor_ecology_analytics(engine.timeline_id)


@app.get("/api/analytics/rumor_ecology/csv")
async def api_rumor_ecology_csv():
    rows = engine.db.export_rumor_hops(engine.timeline_id)
    buf = io.StringIO()
    cols = [
        "id", "timeline_id", "day", "phase", "rumor_id", "hop", "from_id", "to_id", "room",
        "origin_about_id", "current_about_id", "bunker_rations", "bunker_water", "scarcity_tier",
        "speaker_stress", "speaker_hunger", "speaker_energy", "listener_stress",
        "stress_elevated", "chain_stress_elevated", "baseline_mutated", "stress_mutated",
        "any_mutated", "fidelity", "fact_fidelity", "tone_fidelity", "tone_to_fact_ratio",
        "origin_tone", "current_tone", "blame_bend", "pre_council_window",
        "speaker_is_saboteur", "speaker_suspicion", "speaker_suspicion_bucket",
        "is_matched_seed", "seed_tag", "events_per_hour", "origin_text", "heard_text",
    ]
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return PlainTextResponse(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="rumor_ecology_hops.csv"'},
    )


class MatchedRumorReq(BaseModel):
    seed_tag: str = "matched_supply_v3"
    witness_id: str | None = None
    about_id: str | None = None
    room: str | None = None
    tone: str = "cautious"
    text: str | None = None


@app.post("/api/rumors/inject_matched")
async def api_inject_matched_rumor(req: MatchedRumorReq):
    r = engine.inject_matched_rumor(
        seed_tag=req.seed_tag,
        witness_id=req.witness_id,
        about_id=req.about_id,
        room=req.room,
        tone=req.tone,
        text=req.text,
    )
    if not r:
        raise HTTPException(status_code=400, detail="Need at least 2 living indoor residents")
    return {"ok": True, "rumor": r.to_dict()}
