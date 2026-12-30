import unittest
from datetime import datetime, timedelta

from transit import alerts, saved

TRIP = {"id": "1", "name": "x", "days": [2], "arrive": "10:00", "lead": 20, "from": "a", "to": "b"}
WED = datetime(2026, 12, 30, 8, 0)


def finds(clock):
    return lambda trip, arrival: {"leave": arrival.replace(hour=clock[0], minute=clock[1]), "text": "t"}


class Alerts(unittest.TestCase):
    def test_next_arrival_skips_to_the_chosen_day(self):
        self.assertEqual(alerts.next_arrival(TRIP, WED), WED.replace(hour=10))
        self.assertEqual(alerts.next_arrival(TRIP, WED.replace(hour=11)), datetime(2027, 1, 6, 10, 0))

    def test_warns_before_and_at_departure_once_each(self):
        state, find = {}, finds((9, 0))
        said = []
        for minute in range(0, 75):
            said += [title for title, _ in alerts.due(state, TRIP, WED + timedelta(minutes=minute), find)]
        self.assertEqual(len(said), 2)
        self.assertIn("20", said[0])
        self.assertIn("עכשיו", said[1])

    def test_a_failed_check_is_said_and_not_called_no_route(self):
        def broken(trip, arrival):
            raise OSError("down")
        titles = [t for t, _ in alerts.due({}, TRIP, WED, broken)]
        self.assertEqual(len(titles), 1)
        self.assertIn("לא הצלחתי", titles[0])

    def test_bad_input_is_refused(self):
        for change in ({"days": []}, {"arrive": "25:00"}, {"name": " "}, {"from": None}):
            with self.assertRaises(ValueError):
                saved.clean({**TRIP, **change})


if __name__ == "__main__":
    unittest.main()
