from datetime import date
import re

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.datastructures import FormData
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import require_user, templates
from app.models import (
    BodyMeasurement,
    Exercise,
    ExerciseSet,
    SavedRoutine,
    SavedRoutineDay,
    User,
    WorkoutExercise,
    WorkoutSession,
)
from app.services.progression_service import EFFORTS, build_targets, exercise_histories


router = APIRouter()


def _get_user_session(db: Session, user: User, session_id: int) -> WorkoutSession:
    session = (
        db.scalars(
            select(WorkoutSession)
            .where(WorkoutSession.id == session_id, WorkoutSession.user_id == user.id)
            .options(
                joinedload(WorkoutSession.saved_routine),
                joinedload(WorkoutSession.exercises).joinedload(WorkoutExercise.exercise),
                joinedload(WorkoutSession.exercises).joinedload(WorkoutExercise.sets),
            )
        )
        .unique()
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Entrenamiento no encontrado")
    return session


def _float_or_none(value: str | None) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(str(value).replace(",", "."))
    except ValueError:
        return None


def _int_or_none(value: str | None) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _first_int(value: str | None, default: int) -> int:
    match = re.search(r"\d+", value or "")
    if not match:
        return default
    return int(match.group(0))


def _rest_seconds(value: str | None) -> int | None:
    match = re.search(r"\d+", value or "")
    if not match:
        return None
    amount = int(match.group(0))
    if "min" in (value or "").lower():
        return amount * 60
    return amount


def _is_timed(exercise: Exercise) -> bool:
    return exercise.exercise_type == "cardio"


def _calories_from_form(form: FormData) -> tuple[int | None, bool]:
    value = _float_or_none(str(form.get("calories") or ""))
    if value is None or not 0 <= value <= 20000:
        return None, False
    return round(value), form.get("calories_manual") == "1"


def _body_weight(db: Session, user: User, on_date: date) -> float:
    measured = db.scalars(
        select(BodyMeasurement.weight_kg)
        .where(
            BodyMeasurement.user_id == user.id,
            BodyMeasurement.weight_kg.is_not(None),
            BodyMeasurement.date <= on_date,
        )
        .order_by(BodyMeasurement.date.desc(), BodyMeasurement.id.desc())
        .limit(1)
    ).first()
    return measured or user.body_weight_kg or 75


def _parse_workout_form(form: FormData, db: Session) -> tuple[date | None, str | None, list[WorkoutExercise], str | None]:
    try:
        session_date = date.fromisoformat(str(form.get("date")))
    except ValueError:
        return None, None, [], "La fecha no es valida."

    exercise_ids = form.getlist("exercise_id")
    exercise_notes = form.getlist("exercise_notes")
    efforts = form.getlist("exercise_effort")
    entries: list[WorkoutExercise] = []

    for index, raw_exercise_id in enumerate(exercise_ids):
        exercise_id = _int_or_none(str(raw_exercise_id))
        if not exercise_id:
            continue
        exercise = db.get(Exercise, exercise_id)
        if not exercise:
            continue

        entry = WorkoutExercise(
            exercise=exercise,
            order_index=index,
            notes=exercise_notes[index] if index < len(exercise_notes) else None,
            effort=efforts[index] if index < len(efforts) and efforts[index] in EFFORTS else None,
        )
        weights = form.getlist(f"set_weight_{index}")
        reps = form.getlist(f"set_reps_{index}")
        rests = form.getlist(f"set_rest_{index}")
        notes = form.getlist(f"set_notes_{index}")

        durations = form.getlist(f"set_duration_{index}")
        timed = _is_timed(exercise)

        for set_index, raw_value in enumerate(durations if timed else reps):
            duration_value = None
            if timed:
                duration_value = _float_or_none(str(raw_value))
                if duration_value is None or not 0 < duration_value <= 1440:
                    continue
                reps_value, weight_value = 0, 0
            else:
                reps_value = _int_or_none(str(raw_value))
                if reps_value is None or reps_value <= 0:
                    continue
                weight_value = _float_or_none(str(weights[set_index])) if set_index < len(weights) else 0
            rest_value = _int_or_none(str(rests[set_index])) if set_index < len(rests) else None
            entry.sets.append(
                ExerciseSet(
                    set_number=len(entry.sets) + 1,
                    weight=max(weight_value or 0, 0),
                    reps=reps_value,
                    rest_seconds=rest_value,
                    duration_minutes=duration_value,
                    notes=notes[set_index] if set_index < len(notes) else None,
                )
            )

        if entry.sets:
            entries.append(entry)

    if not entries:
        return session_date, str(form.get("notes") or ""), [], "Anade al menos un ejercicio con una serie valida."
    return session_date, str(form.get("notes") or ""), entries, None


def _exercise_options(db: Session) -> list[Exercise]:
    return list(db.scalars(select(Exercise).order_by(Exercise.primary_muscle, Exercise.name)).all())


def _last_exercise_weights(db: Session, user: User, exclude_session_id: int | None = None) -> dict[int, float]:
    sessions = (
        db.scalars(
            select(WorkoutSession)
            .where(WorkoutSession.user_id == user.id)
            .options(
                joinedload(WorkoutSession.exercises).joinedload(WorkoutExercise.sets),
            )
            .order_by(WorkoutSession.date.desc(), WorkoutSession.id.desc())
        )
        .unique()
        .all()
    )
    weights: dict[int, float] = {}
    for session in sessions:
        if exclude_session_id and session.id == exclude_session_id:
            continue
        for entry in session.exercises:
            if entry.exercise_id in weights or not entry.sets:
                continue
            weights[entry.exercise_id] = entry.sets[-1].weight
    return weights


def _progression_targets(
    db: Session,
    user: User,
    session: WorkoutSession | None,
    selected_day: SavedRoutineDay | None,
) -> dict[int, dict]:
    histories = exercise_histories(
        db,
        user,
        exclude_session_id=session.id if session else None,
        until=session.date if session else None,
    )
    # El rango de repeticiones de la rutina manda sobre el 8-12 por defecto.
    day = selected_day
    if not day and session and session.saved_routine:
        day = next((d for d in session.saved_routine.days if d.name == session.routine_day_name), None)
    rep_texts = {item.exercise_id: item.reps for item in day.exercises} if day else {}
    return build_targets(histories, rep_texts)


def _saved_routine_options(db: Session, user: User) -> list[SavedRoutine]:
    return list(
        db.scalars(
            select(SavedRoutine)
            .where(SavedRoutine.user_id == user.id)
            .options(joinedload(SavedRoutine.days).joinedload(SavedRoutineDay.exercises))
            .order_by(SavedRoutine.created_at.desc(), SavedRoutine.id.desc())
        )
        .unique()
        .all()
    )


def _get_saved_routine(db: Session, user: User, routine_id: int) -> SavedRoutine:
    routine = (
        db.scalars(
            select(SavedRoutine)
            .where(SavedRoutine.id == routine_id, SavedRoutine.user_id == user.id)
            .options(joinedload(SavedRoutine.days).joinedload(SavedRoutineDay.exercises))
        )
        .unique()
        .first()
    )
    if not routine:
        raise HTTPException(status_code=404, detail="Rutina guardada no encontrada")
    return routine


def _selected_routine_day(routine: SavedRoutine | None, routine_day_id: int | None) -> SavedRoutineDay | None:
    if not routine or not routine.days:
        return None
    if routine_day_id:
        for day in routine.days:
            if day.id == routine_day_id:
                return day
    return routine.days[0]


def _routine_day_entries(
    db: Session,
    routine_day: SavedRoutineDay | None,
    last_weights: dict[int, float],
) -> list[dict]:
    if not routine_day:
        return []

    entries: list[dict] = []
    for routine_exercise in routine_day.exercises:
        if not routine_exercise.exercise_id:
            continue
        exercise = db.get(Exercise, routine_exercise.exercise_id)
        if not exercise:
            continue
        set_count = max(1, min(_first_int(routine_exercise.sets, 3), 8))
        reps = max(1, _first_int(routine_exercise.reps, 10))
        rest_seconds = _rest_seconds(routine_exercise.rest)
        duration = None
        if _is_timed(exercise):
            in_minutes = "min" in (routine_exercise.reps or "").lower()
            duration = _first_int(routine_exercise.reps, 10) if in_minutes else 10
            set_count = set_count if in_minutes else 1
        entries.append(
            {
                "exercise_id": exercise.id,
                "exercise": exercise,
                "notes": routine_exercise.notes or "",
                "sets": [
                    {
                        "weight": last_weights.get(exercise.id, 0),
                        "reps": reps,
                        "rest_seconds": rest_seconds,
                        "duration_minutes": duration,
                        "notes": "",
                    }
                    for _ in range(set_count)
                ],
            }
        )
    return entries


def _workout_form_context(
    request: Request,
    user: User,
    db: Session,
    session: WorkoutSession | None,
    mode: str,
    selected_routine: SavedRoutine | None = None,
    selected_day: SavedRoutineDay | None = None,
    prefill_entries: list[dict] | None = None,
    error: str | None = None,
    today: str | None = None,
) -> dict:
    return {
        "request": request,
        "user": user,
        "body_weight": _body_weight(db, user, session.date if session else date.today()),
        "session": session,
        "exercises": _exercise_options(db),
        "last_weights": _last_exercise_weights(db, user, session.id if session else None),
        "saved_routines": _saved_routine_options(db, user),
        "selected_routine": selected_routine or (session.saved_routine if session else None),
        "selected_day": selected_day,
        "prefill_entries": prefill_entries or [],
        "targets": _progression_targets(db, user, session, selected_day),
        "today": today or date.today().isoformat(),
        "mode": mode,
        "error": error,
    }


def _routine_from_form(db: Session, user: User, form: FormData) -> tuple[SavedRoutine | None, str | None]:
    routine_id = _int_or_none(str(form.get("saved_routine_id") or ""))
    if not routine_id:
        return None, None
    routine = _get_saved_routine(db, user, routine_id)
    routine_day_name = str(form.get("routine_day_name") or "").strip() or None
    return routine, routine_day_name


@router.get("/workouts")
def workout_history(request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    sessions = (
        db.scalars(
            select(WorkoutSession)
            .where(WorkoutSession.user_id == user.id)
            .options(
                joinedload(WorkoutSession.saved_routine),
                joinedload(WorkoutSession.exercises).joinedload(WorkoutExercise.exercise),
                joinedload(WorkoutSession.exercises).joinedload(WorkoutExercise.sets),
            )
            .order_by(WorkoutSession.date.desc(), WorkoutSession.id.desc())
        )
        .unique()
        .all()
    )
    return templates.TemplateResponse(
        "workout_history.html",
        {"request": request, "user": user, "sessions": sessions},
    )


@router.get("/workouts/new")
def new_workout(
    request: Request,
    routine_id: str | None = None,
    routine_day_id: str | None = None,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    selected_routine_id = _int_or_none(routine_id)
    selected_day_id = _int_or_none(routine_day_id)
    selected_routine = _get_saved_routine(db, user, selected_routine_id) if selected_routine_id else None
    selected_day = _selected_routine_day(selected_routine, selected_day_id)
    last_weights = _last_exercise_weights(db, user)
    return templates.TemplateResponse(
        "workout_form.html",
        _workout_form_context(
            request,
            user,
            db,
            session=None,
            mode="create",
            selected_routine=selected_routine,
            selected_day=selected_day,
            prefill_entries=_routine_day_entries(db, selected_day, last_weights),
        ),
    )


@router.post("/workouts/new")
async def create_workout(request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    form = await request.form()
    session_date, notes, entries, error = _parse_workout_form(form, db)
    selected_routine, routine_day_name = _routine_from_form(db, user, form)
    if error:
        return templates.TemplateResponse(
            "workout_form.html",
            _workout_form_context(
                request,
                user,
                db,
                session=None,
                mode="create",
                selected_routine=selected_routine,
                error=error,
                today=str(form.get("date") or date.today().isoformat()),
            ),
            status_code=400,
        )

    session = WorkoutSession(
        user_id=user.id,
        saved_routine_id=selected_routine.id if selected_routine else None,
        routine_day_name=routine_day_name,
        date=session_date,
        notes=notes,
    )
    session.calories, session.calories_manual = _calories_from_form(form)
    session.exercises.extend(entries)
    db.add(session)
    db.commit()
    return RedirectResponse("/workouts", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/workouts/{session_id}/edit")
def edit_workout(
    request: Request,
    session_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    session = _get_user_session(db, user, session_id)
    return templates.TemplateResponse(
        "workout_form.html",
        _workout_form_context(request, user, db, session=session, mode="edit"),
    )


@router.post("/workouts/{session_id}/edit")
async def update_workout(
    request: Request,
    session_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    session = _get_user_session(db, user, session_id)
    form = await request.form()
    session_date, notes, entries, error = _parse_workout_form(form, db)
    selected_routine, routine_day_name = _routine_from_form(db, user, form)
    if error:
        return templates.TemplateResponse(
            "workout_form.html",
            _workout_form_context(
                request,
                user,
                db,
                session=session,
                mode="edit",
                selected_routine=selected_routine,
                error=error,
            ),
            status_code=400,
        )

    session.date = session_date
    session.notes = notes
    session.calories, session.calories_manual = _calories_from_form(form)
    session.saved_routine_id = selected_routine.id if selected_routine else None
    session.routine_day_name = routine_day_name
    session.exercises.clear()
    session.exercises.extend(entries)
    db.add(session)
    db.commit()
    return RedirectResponse("/workouts", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/workouts/{session_id}/delete")
def delete_workout(
    session_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    session = _get_user_session(db, user, session_id)
    db.delete(session)
    db.commit()
    return RedirectResponse("/workouts", status_code=status.HTTP_303_SEE_OTHER)
