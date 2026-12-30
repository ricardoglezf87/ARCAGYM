"""Unifica ejercicios duplicados sin perder historial ni rutinas.

Sin dependencias externas: `run(sql, params)` ejecuta una sentencia y devuelve
un resultado con `fetchone()`, ya sea de SQLAlchemy o de sqlite3.
"""

import json
from pathlib import Path


MERGES_PATH = Path(__file__).resolve().parents[1] / "seed" / "exercise_merges.json"


def load_merges() -> dict[str, list[str]]:
    with MERGES_PATH.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


def merged_slugs() -> set[str]:
    return {slug for slugs in load_merges().values() for slug in slugs}


def _exercise(run, slug: str):
    return run(
        "SELECT id, name, primary_muscle FROM exercises WHERE slug = :slug", {"slug": slug}
    ).fetchone()


def pending_merges(run) -> list[tuple]:
    """Pares (duplicado, ejercicio que se queda) que siguen en la base de datos."""
    pending = []
    for keep_slug, old_slugs in load_merges().items():
        keep = _exercise(run, keep_slug)
        if not keep:
            continue
        for old_slug in old_slugs:
            old = _exercise(run, old_slug)
            if old:
                pending.append((old, keep))
    return pending


def apply_merges(run, pending: list[tuple]) -> None:
    for old, keep in pending:
        params = {"old": old[0], "keep": keep[0]}
        run("UPDATE workout_exercises SET exercise_id = :keep WHERE exercise_id = :old", params)
        run(
            "UPDATE saved_routine_exercises SET exercise_id = :keep, name = :name, "
            "primary_muscle = :muscle WHERE exercise_id = :old",
            {**params, "name": keep[1], "muscle": keep[2]},
        )
        run("DELETE FROM exercises WHERE id = :old", {"old": old[0]})
