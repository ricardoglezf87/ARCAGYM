import json
import sqlite3
import unittest

from app.services.exercise_merge_service import MERGES_PATH, apply_merges, load_merges, merged_slugs, pending_merges


class ExerciseMergeTests(unittest.TestCase):
    def test_merges_reference_existing_seed_exercises(self):
        seed_path = MERGES_PATH.with_name("exercises_seed.json")
        with seed_path.open(encoding="utf-8-sig") as file:
            slugs = {item["slug"] for item in json.load(file)["exercises"]}
        self.assertLessEqual(merged_slugs() | set(load_merges()), slugs)
        self.assertFalse(merged_slugs() & set(load_merges()))

    def test_moves_history_and_routines_to_the_kept_exercise(self):
        db = sqlite3.connect(":memory:")
        db.executescript(
            """
            CREATE TABLE exercises (id INTEGER PRIMARY KEY, slug TEXT, name TEXT, primary_muscle TEXT);
            CREATE TABLE workout_exercises (id INTEGER PRIMARY KEY, exercise_id INTEGER);
            CREATE TABLE saved_routine_exercises
                (id INTEGER PRIMARY KEY, exercise_id INTEGER, name TEXT, primary_muscle TEXT);
            INSERT INTO exercises VALUES
                (1, 'extension-cuadriceps-maquina', 'Extension', 'Cuadriceps'),
                (2, 'leg-extension', 'Leg extension', 'Cuadriceps');
            INSERT INTO workout_exercises VALUES (1, 1), (2, 2);
            INSERT INTO saved_routine_exercises VALUES (1, 2, 'Leg extension', 'Cuadriceps');
            """
        )

        apply_merges(db.execute, pending_merges(db.execute))

        self.assertEqual(db.execute("SELECT exercise_id FROM workout_exercises").fetchall(), [(1,), (1,)])
        self.assertEqual(
            db.execute("SELECT exercise_id, name FROM saved_routine_exercises").fetchall(), [(1, "Extension")]
        )
        self.assertEqual(db.execute("SELECT id FROM exercises").fetchall(), [(1,)])
        self.assertEqual(pending_merges(db.execute), [])


if __name__ == "__main__":
    unittest.main()
