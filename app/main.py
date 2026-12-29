from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.dependencies import get_or_create_local_user
from app.routers import backup, clinical, dashboard, exercises, measurements, profile, recommendations, stats, workouts
from app.services.clinical_seed_service import seed_clinical_analyses
from app.services.exercise_merge_service import apply_merges, pending_merges
from app.services.exercise_seed_service import seed_exercises
from app.services.local_routine_service import ensure_personal_routine
from app.services.schema_service import ensure_schema_upgrades


def merge_duplicate_exercises(db) -> None:
    def run(sql, params):
        return db.execute(text(sql), params)

    pending = pending_merges(run)
    if not pending:
        return
    database_path = backup._sqlite_database_path()
    if database_path and database_path.exists():
        backup._create_sqlite_backup(database_path)
    apply_merges(run, pending)
    db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)
    with SessionLocal() as db:
        seed_exercises(db)
        merge_duplicate_exercises(db)
        user = get_or_create_local_user(db)
        seed_clinical_analyses(db, user)
        ensure_personal_routine(db, user)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(dashboard.router)
app.include_router(exercises.router)
app.include_router(workouts.router)
app.include_router(measurements.router)
app.include_router(clinical.router)
app.include_router(stats.router)
app.include_router(recommendations.router)
app.include_router(profile.router)
app.include_router(backup.router)


@app.get("/")
def index():
    return RedirectResponse("/dashboard")
