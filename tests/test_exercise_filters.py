import unittest

from app.services.exercise_filters import muscle_zones


class MuscleZonesTest(unittest.TestCase):
    def test_chest_zones_are_separate(self):
        zones = muscle_zones("Pecho inferior (porción esternocostal inferior)", "Pecho")
        self.assertEqual(zones, [("Pecho", "Pecho inferior")])

    def test_whole_muscle_exercises_count_for_every_head(self):
        zones = muscle_zones("Tríceps braquial (tres cabezas)", "Tríceps")
        self.assertEqual(len(zones), 3)

    def test_leg_curl_is_not_listed_as_biceps(self):
        zones = muscle_zones("Isquiosurales (bíceps femoral)", "Piernas")
        self.assertEqual(zones, [("Piernas", "Isquiosurales")])


if __name__ == "__main__":
    unittest.main()
