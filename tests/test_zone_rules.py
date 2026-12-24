import unittest

from modules.zone_rules import Zone, ZoneEventEngine


class ZoneRuleTests(unittest.TestCase):
    def setUp(self):
        self.engine = ZoneEventEngine([Zone("Stockroom", 25, 25, 50, 50)], linger_seconds=5, confirmation_frames=2)
        self.frame = (100, 100)

    def update(self, x, second, track=7):
        return self.engine.update(track, (x, 50), self.frame, second)

    def test_confirmed_entry_requires_outside_then_inside(self):
        self.assertEqual(self.update(10, 0), [])
        self.assertEqual(self.update(10, 1), [])
        self.assertEqual(self.update(40, 2), [])
        events = self.update(40, 3)
        self.assertEqual([e["event_type"] for e in events], ["ENTRY"])
        self.assertEqual(events[0]["video_timestamp"], 3)

    def test_stay_uses_video_time_and_fires_once(self):
        for t, x in [(0, 10), (1, 10), (2, 40), (3, 40)]:
            self.update(x, t)
        self.assertEqual(self.update(40, 7), [])
        self.assertEqual([e["event_type"] for e in self.update(40, 8)], ["STAY"])
        self.assertEqual(self.update(40, 20), [])

    def test_entry_then_stay_events_are_generated_on_video_timeline(self):
        events = []
        for x, t in [(10, 0), (10, 1), (40, 2), (40, 3), (40, 7), (40, 8)]:
            events.extend(self.update(x, t))
        self.assertEqual([event["event_type"] for event in events], ["ENTRY", "STAY"])
        self.assertEqual([event["video_timestamp"] for event in events], [3.0, 8.0])

    def test_exit_and_reentry_allows_new_entry(self):
        for t, x in [(0, 10), (1, 10), (2, 40), (3, 40)]: self.update(x, t)
        self.assertEqual(self.update(10, 4), [])
        self.assertEqual(self.update(10, 5), [])
        self.assertEqual(self.update(40, 6), [])
        self.assertEqual([e["event_type"] for e in self.update(40, 7)], ["ENTRY"])

    def test_person_starting_inside_does_not_create_entry(self):
        self.assertEqual(self.update(40, 0), [])
        self.assertEqual(self.update(40, 1), [])

    def test_person_starting_inside_gets_stay_timer_without_fabricated_entry(self):
        self.assertEqual(self.update(40, 0), [])
        self.assertEqual(self.engine.active_stay_timers, 1)
        self.assertEqual(self.update(40, 4.99), [])
        self.assertEqual([e["event_type"] for e in self.update(40, 5)], ["STAY"])
        self.assertEqual(self.engine.active_stay_timers, 0)
        self.assertEqual(self.update(40, 8), [])

    def test_track_seen_inside_can_exit_and_confirm_a_later_entry(self):
        self.assertEqual(self.update(40, 0), [])  # Initial state is inside; no ENTRY inferred.
        self.assertEqual(self.update(10, 1), [])
        self.assertEqual(self.update(10, 2), [])  # Confirmed exit arms the next entry.
        self.assertEqual(self.update(40, 3), [])
        self.assertEqual([e["event_type"] for e in self.update(40, 4)], ["ENTRY"])

    def test_pixel_coordinates_convert_to_zone_percentages(self):
        engine = ZoneEventEngine([Zone("Middle", 20, 40, 40, 40)], confirmation_frames=2)
        self.assertEqual(engine.update(2, (10, 50), (200, 100), 0), [])
        self.assertEqual(engine.update(2, (10, 50), (200, 100), 1), [])
        self.assertEqual(engine.update(2, (60, 50), (200, 100), 2), [])
        self.assertEqual([e["event_type"] for e in engine.update(2, (60, 50), (200, 100), 3)], ["ENTRY"])


if __name__ == "__main__":
    unittest.main()
