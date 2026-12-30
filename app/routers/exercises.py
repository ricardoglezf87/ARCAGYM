from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_user, templates
from app.models import Exercise, User
from app.services.exercise_filters import equipment_options, matches_filters, muscle_options
from app.services.external_sources_service import ExternalSourcesService


router = APIRouter()


@router.get("/exercises")
def exercise_library(
    request: Request,
    q: str = "",
    group: str = "",
    zone: str = "",
    equipment: str = "",
    level: str = "",
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    query = select(Exercise).order_by(Exercise.primary_muscle, Exercise.name)
    if q.strip():
        query = query.where(Exercise.name.ilike(f"%{q.strip()}%"))
    if level:
        query = query.where(Exercise.recommended_level == level)

    # La zona depende del musculo: se descarta si no pertenece al elegido.
    zones_by_group = dict(muscle_options())
    if zone not in zones_by_group.get(group, []):
        zone = ""

    exercises = [
        exercise
        for exercise in db.scalars(query).all()
        if matches_filters(exercise, group, zone, equipment)
    ]
    external_results = ExternalSourcesService().search_exercises(q)
    levels = db.scalars(
        select(Exercise.recommended_level).distinct().order_by(Exercise.recommended_level)
    ).all()

    return templates.TemplateResponse(
        "exercises.html",
        {
            "request": request,
            "user": user,
            "exercises": exercises,
            "muscle_options": muscle_options(),
            "equipment_options": equipment_options(),
            "levels": levels,
            "filters": {"q": q, "group": group, "zone": zone, "equipment": equipment, "level": level},
            "external_results": external_results,
        },
    )


@router.get("/exercises/{exercise_id}")
def exercise_detail(
    request: Request,
    exercise_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    exercise = db.get(Exercise, exercise_id)
    if not exercise:
        raise HTTPException(status_code=404, detail="Ejercicio no encontrado")
    return templates.TemplateResponse(
        "exercise_detail.html",
        {"request": request, "user": user, "exercise": exercise},
    )
