"""Reto del dia y semaforo de cada ejercicio (doble progresion).

Primero se suben repeticiones dentro del rango y, al llegar al tope en todas las
series, se sube el peso.
"""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import User, WorkoutExercise, WorkoutSession
from app.services.exercise_filters import equipment_groups
from app.services.stats_service import epley_1rm


DEFAULT_REP_RANGE = (8, 12)
STALL_SESSIONS = 3
EFFORTS = ("facil", "justo", "limite")


def parse_rep_range(value: str | None) -> tuple[int, int]:
    match = re.search(r"(\d+)\s*(?:-|–|a)\s*(\d+)", value or "")
    if match:
        low, high = int(match.group(1)), int(match.group(2))
        if 0 < low < high:
            return low, high
    return DEFAULT_REP_RANGE


def weight_step(equipment: str | None) -> float:
    groups = equipment_groups(equipment)
    return 2.0 if "Mancuernas" in groups and "Barra y peso libre" not in groups else 2.5


def has_progression(exercise) -> bool:
    return exercise.exercise_type not in ("cardio", "movilidad") and exercise.category_label != "Movilidad"


def format_weight(weight: float) -> str:
    return f"{round(weight, 2):g}".replace(".", ",")


def _top_sets(sets: list[tuple[float, int]]) -> tuple[float, list[int]]:
    """Peso de trabajo (el mayor de la sesion) y repeticiones hechas con el."""
    top = max(weight for weight, _ in sets)
    return top, [reps for weight, reps in sets if weight == top]


def _score(sets: list[tuple[float, int]]) -> float:
    if any(weight > 0 for weight, _ in sets):
        return max(epley_1rm(weight, reps) for weight, reps in sets)
    return float(sum(reps for _, reps in sets))


def _sessions_without_record(history: list[dict]) -> int:
    best, best_index = None, 0
    for index, session in enumerate(history):
        score = _score(session["sets"])
        if best is None or score > best + 0.01:
            best, best_index = score, index
    return len(history) - 1 - best_index


def build_target(history: list[dict], rep_range: tuple[int, int] = DEFAULT_REP_RANGE, step: float = 2.5) -> dict | None:
    """Objetivo para la proxima sesion.

    `history` va de la sesion mas antigua a la mas reciente; cada elemento es
    {"date": str, "sets": [(peso, reps)], "effort": str | None}.
    """
    if not history:
        return None

    low, high = rep_range
    last = history[-1]
    weight, reps = _top_sets(last["sets"])
    effort = last.get("effort")
    stale = _sessions_without_record(history)
    ready = min(reps) >= high
    stalled = stale >= STALL_SESSIONS

    if stale == 0 and len(history) > 1:
        status, label = "green", "Progresando"
    elif stalled:
        status, label = "red", "Estancado"
    else:
        status, label = "yellow", "Sin cambios" if len(history) > 1 else "Primera referencia"

    target_weight = weight
    if ready and weight > 0 and effort != "limite":
        status, label = "green", "Toca subir peso"
        target_weight = weight + step
        target_reps = [low] * len(reps)
        message = f"Hiciste todas las series a {high} o mas: sube a {format_weight(target_weight)} kg."
    elif ready and weight > 0:
        target_reps = list(reps)
        message = "Llegaste al tope pero al limite: repite y afianzalo antes de subir."
    elif ready:
        status, label = "green", "Toca complicarlo"
        target_reps = list(reps)
        message = "Ya llegas al tope: anade lastre o pasa a una variante mas dificil."
    elif stalled and weight > 0 and (effort == "limite" or min(reps) < low):
        target_weight = max(step, int(weight * 0.9 / step) * step)
        target_reps = [low] * len(reps)
        message = (
            f"{stale} sesiones sin mejorar: baja a {format_weight(target_weight)} kg, "
            "coge impulso y vuelve a subir (o cambia de variante)."
        )
    else:
        target_reps = list(reps)
        if effort == "facil":
            target_reps = [min(high, value + 1) if value < high else value for value in target_reps]
            message = "Te resulto facil: una repeticion mas en cada serie."
        else:
            weakest = target_reps.index(min(target_reps))
            target_reps[weakest] += 1
            message = "Intenta una repeticion mas en la serie mas floja."
        if stalled:
            message = f"{stale} sesiones sin mejorar. {message} Si no sale, prueba otra variante."

    reps_text = ", ".join(str(value) for value in target_reps)
    return {
        "status": status,
        "label": label,
        "weight": round(target_weight, 2),
        "reps": target_reps,
        "title": f"{format_weight(target_weight)} kg x {reps_text}" if target_weight else f"{reps_text} reps",
        "message": message,
        "last": (
            f"{format_weight(weight)} kg x " if weight else ""
        ) + ", ".join(str(value) for value in reps),
        "last_date": last.get("date"),
    }


def exercise_histories(
    db: Session,
    user: User,
    exclude_session_id: int | None = None,
    until=None,
) -> dict[int, dict]:
    """Historial de fuerza por ejercicio: {id: {"exercise": ..., "history": [...]}}."""
    query = (
        select(WorkoutSession)
        .where(WorkoutSession.user_id == user.id)
        .options(
            joinedload(WorkoutSession.exercises).joinedload(WorkoutExercise.exercise),
            joinedload(WorkoutSession.exercises).joinedload(WorkoutExercise.sets),
        )
        .order_by(WorkoutSession.date, WorkoutSession.id)
    )
    if until:
        query = query.where(WorkoutSession.date <= until)

    result: dict[int, dict] = {}
    for session in db.scalars(query).unique().all():
        if session.id == exclude_session_id:
            continue
        merged: dict[int, dict] = {}
        for entry in session.exercises:
            if not has_progression(entry.exercise):
                continue
            sets = [(item.weight or 0, item.reps) for item in entry.sets if item.reps]
            if not sets:
                continue
            day = merged.setdefault(
                entry.exercise_id,
                {"exercise": entry.exercise, "date": session.date.isoformat(), "sets": [], "effort": None},
            )
            day["sets"].extend(sets)
            day["effort"] = entry.effort or day["effort"]
        for exercise_id, day in merged.items():
            exercise = day.pop("exercise")
            result.setdefault(exercise_id, {"exercise": exercise, "history": []})["history"].append(day)
    return result


def build_targets(histories: dict[int, dict], rep_texts: dict[int, str] | None = None) -> dict[int, dict]:
    rep_texts = rep_texts or {}
    return {
        exercise_id: build_target(
            data["history"],
            parse_rep_range(rep_texts.get(exercise_id)),
            weight_step(data["exercise"].equipment),
        )
        for exercise_id, data in histories.items()
    }


def traffic_light(db: Session, user: User) -> list[dict]:
    """Ejercicios entrenados, primero los estancados."""
    histories = exercise_histories(db, user)
    targets = build_targets(histories)
    order = {"red": 0, "yellow": 1, "green": 2}
    rows = [
        {"id": exercise_id, "name": histories[exercise_id]["exercise"].name, **target}
        for exercise_id, target in targets.items()
    ]
    return sorted(rows, key=lambda row: (order[row["status"]], row["name"]))
