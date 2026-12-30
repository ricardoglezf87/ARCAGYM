"""Clasificacion unica de ejercicios por musculo, zona y material.

La usan la biblioteca de ejercicios y la ventana de seleccion, para que los
filtros se llamen igual en todas las pantallas.
"""

import re
import unicodedata


# (musculo, patron, [(zona, patron), ...])
MUSCLE_GROUPS = [
    ("Pecho", r"pecho", [
        ("Pecho superior", r"pecho superior"),
        ("Pecho medio", r"pecho medio"),
        ("Pecho inferior", r"pecho inferior"),
    ]),
    ("Espalda", r"dorsal ancho|espalda|erectores|columna", [
        ("Dorsal ancho", r"^dorsal ancho"),
        ("Espalda media", r"espalda media"),
        ("Lumbar", r"erectores"),
    ]),
    ("Trapecio", r"^trapecio", []),
    ("Hombros", r"^deltoides|^hombros|manguito", [
        ("Deltoides anterior", r"^deltoides anterior"),
        ("Deltoides lateral", r"^deltoides lateral"),
        ("Deltoides posterior", r"^deltoides posterior"),
    ]),
    ("Bíceps", r"^biceps|^braqui", [
        ("Bíceps, cabeza larga", r"^biceps.*(cabeza larga|cabezas larga y corta)"),
        ("Bíceps, cabeza corta", r"^biceps.*(cabeza corta|cabezas larga y corta)"),
        ("Braquial y braquiorradial", r"^braqui|\+ braquiorradial"),
    ]),
    ("Tríceps", r"^triceps", [
        ("Tríceps, cabeza larga", r"cabeza larga|tres cabezas"),
        ("Tríceps, cabeza lateral", r"cabeza lateral|tres cabezas"),
        ("Tríceps, cabeza medial", r"cabeza medial|tres cabezas"),
    ]),
    ("Antebrazo", r"antebrazo|de muneca|agarre", [
        ("Flexores de muñeca", r"flexores de muneca"),
        ("Extensores de muñeca", r"extensores de muneca"),
        ("Agarre", r"agarre"),
        ("Pronadores y supinadores", r"pronadores|supinadores"),
    ]),
    ("Abdomen", r"abdom|oblicuo|core", [
        ("Abdominal superior", r"enfasis superior"),
        ("Abdominal inferior", r"enfasis inferior"),
        ("Oblicuos", r"oblicuo"),
        ("Abdomen profundo", r"transverso|core profundo"),
    ]),
    ("Glúteos", r"gluteo", [
        ("Glúteo mayor", r"gluteo mayor"),
        ("Glúteo medio", r"gluteo medio"),
    ]),
    ("Piernas", r"cuadriceps|isquio|aductores", [
        ("Cuádriceps", r"cuadriceps"),
        ("Isquiosurales", r"isquio"),
        ("Aductores", r"aductores"),
    ]),
    ("Gemelos", r"gastrocnemio|gemelos|soleo|tibial|tobillo", [
        ("Gastrocnemio", r"gastrocnemio|gemelos"),
        ("Sóleo", r"soleo"),
        ("Tibial anterior", r"tibial"),
    ]),
]
OTHER_GROUPS = ["Cuerpo completo", "Cardio", "Movilidad"]

EQUIPMENT_GROUPS = [
    ("Máquina", r"maquina|multipower"),
    ("Mancuernas", r"mancuerna"),
    ("Barra y peso libre", r"barra(?! de dominadas)|disco|kettlebell|carga libre"),
    ("Polea", r"polea"),
    ("Peso corporal", r"peso corporal|paralelas|barra de dominadas"),
    ("Banda elástica", r"banda"),
]
OTHER_EQUIPMENT = "Otros"


def _normalize(value: str | None) -> str:
    decomposed = unicodedata.normalize("NFD", value or "")
    return "".join(char for char in decomposed if not unicodedata.combining(char)).lower()


def muscle_zones(primary_muscle: str | None, category_label: str | None = None) -> list[tuple[str, str]]:
    """Pares (musculo, zona) de un ejercicio; la zona puede ser cadena vacia."""
    muscle = _normalize(primary_muscle)
    found: list[tuple[str, str]] = []
    for group, pattern, zones in MUSCLE_GROUPS:
        if not re.search(pattern, muscle):
            continue
        matched = [zone for zone, zone_pattern in zones if re.search(zone_pattern, muscle)]
        found.extend((group, zone) for zone in matched or [""])
    if "cuerpo completo" in muscle:
        found.append(("Cuerpo completo", ""))
    if category_label in ("Cardio", "Movilidad"):
        found.append((category_label, ""))
    return found


def equipment_groups(equipment: str | None) -> list[str]:
    text = _normalize(equipment)
    found = [name for name, pattern in EQUIPMENT_GROUPS if re.search(pattern, text)]
    return found or [OTHER_EQUIPMENT]


def muscle_options() -> list[tuple[str, list[str]]]:
    options = [(group, sorted(zone for zone, _ in zones)) for group, _, zones in MUSCLE_GROUPS]
    return options + [(group, []) for group in OTHER_GROUPS]


def equipment_options() -> list[str]:
    return [name for name, _ in EQUIPMENT_GROUPS] + [OTHER_EQUIPMENT]


def matches_filters(exercise, group: str = "", zone: str = "", equipment: str = "") -> bool:
    if group or zone:
        zones = muscle_zones(exercise.primary_muscle, exercise.category_label)
        if not any((not group or g == group) and (not zone or z == zone) for g, z in zones):
            return False
    return not equipment or equipment in equipment_groups(exercise.equipment)
