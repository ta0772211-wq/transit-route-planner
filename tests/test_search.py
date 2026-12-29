"""Offline tests. The routes here are made up and are never shown by the program."""
import unittest
from unittest.mock import patch

from transit import openbus, search


def walk(start, end, minutes):
    return {"mode": "WALK", "duration": minutes * 60, "startTime": start, "endTime": end,
            "from": {"name": "a"}, "to": {"name": "b"}}


def bus(start, end, trip="20261230_10:00_il-Israel-MOT_111_010126", **extra):
    return {"mode": "BUS", "duration": 600, "startTime": start, "endTime": end, "tripId": trip,
            "from": {"name": "a"}, "to": {"name": "b"}, **extra}


def trip(*legs):
    return {"legs": list(legs), "startTime": legs[0]["startTime"], "endTime": legs[-1]["endTime"],
            "duration": 1}


def at(clock):
    return f"2026-12-30T{clock}:00+02:00"


class Limits(unittest.TestCase):
    def test_total_walking_over_15_minutes_is_rejected(self):
        route = trip(walk(at("09:50"), at("10:00"), 10), bus(at("10:00"), at("10:10")),
                     walk(at("10:10"), at("10:16"), 6))
        self.assertFalse(search.fits_limits(route, 5))

    def test_tight_change_is_rejected(self):
        route = trip(bus(at("10:00"), at("10:10")), walk(at("10:10"), at("10:13"), 3),
                     bus(at("10:17"), at("10:30")))
        self.assertFalse(search.fits_limits(route, 5))
        self.assertTrue(search.fits_limits(route, 4))

    def test_third_change_is_rejected(self):
        route = trip(*[bus(at(f"1{h}:00"), at(f"1{h}:10")) for h in range(4)])
        self.assertFalse(search.fits_limits(route, 5))

    def test_cancelled_ride_is_rejected(self):
        self.assertFalse(search.fits_limits(trip(bus(at("10:00"), at("10:10"), cancelled=True)), 5))


class Query(unittest.TestCase):
    def test_friday_and_last_bus_get_a_longer_buffer(self):
        self.assertEqual(search.build_query("a", "b", "depart", "2026-12-30", "10:00")[1], 5)
        self.assertEqual(search.build_query("a", "b", "depart", "2027-01-01", "10:00")[1], 10)
        query, buffer = search.build_query("a", "b", "last", "2026-12-30", "")
        self.assertEqual(buffer, 10)
        self.assertEqual(query["arriveBy"], "true")
        self.assertTrue(query["time"].startswith("2026-12-31T03:00"))


class Verification(unittest.TestCase):
    def test_trip_number_is_taken_from_the_id(self):
        self.assertEqual(openbus.trip_prefix("20261230_06:15_il-Israel-MOT_584874489_281226"), "584874489_")
        self.assertIsNone(openbus.trip_prefix("something-else"))

    def test_two_vehicles_on_one_day_count_once(self):
        planned = [{"gtfs_route__date": d} for d in ("d1", "d2")]
        real = [{"gtfs_route__date": "d1", "first_vehicle_location_id": 1}] * 2
        self.assertEqual(openbus.summarize(planned, real), {"ran": 1, "planned": 2})

    def test_train_is_not_reported_as_never_running(self):
        rows = [{"gtfs_route__route_type": "2", "gtfs_route__date": "d1"}]
        with patch.object(openbus, "_get", return_value=rows):
            self.assertIsNone(openbus.history("x_il-Israel-MOT_1_010126"))

    def test_unverified_ride_is_never_called_proven(self):
        self.assertEqual(search.label({}, None)[0], "planned")
        self.assertEqual(search.label({}, {"ran": 1, "planned": 10})[0], "doubt")
        self.assertEqual(search.label({}, {"ran": 9, "planned": 10})[0], "proven")


class Ordering(unittest.TestCase):
    def test_better_route_with_more_walking_is_shown_apart(self):
        near = trip(bus(at("12:00"), at("12:30")))
        far = trip(walk(at("09:00"), at("09:08"), 8), bus(at("09:08"), at("09:30")),
                   walk(at("09:30"), at("09:39"), 9))
        result = search.search("a", "b", "depart", "2026-12-30", "09:00",
                               plan=lambda q: [near, far], check=lambda t: None)
        self.assertEqual([r["start"] for r in result["routes"]], ["12:00"])
        self.assertEqual([r["walkMinutes"] for r in result["longerWalk"]], [17])

    def test_last_mode_puts_latest_departure_first(self):
        routes = [trip(bus(at("20:00"), at("20:30"))), trip(bus(at("22:00"), at("22:30")))]
        result = search.search("a", "b", "last", "2026-12-30", "", plan=lambda q: routes,
                               check=lambda t: None)
        self.assertEqual(result["routes"][0]["start"], "22:00")


if __name__ == "__main__":
    unittest.main()
