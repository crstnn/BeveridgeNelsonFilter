"""python -m unittest test_limits"""
import tempfile
import threading
import unittest
from datetime import datetime, timezone

import main_api
from limits import RateLimiter, RunSlot, RunSlotBusy, UsageBudget

URL = "/bnf/user-specified-time-series?window=40&delta_select=0&delta=0.05&ib=true&demean=sm&transform=false"
SERIES = [float(row.split(",")[-1]) for row in open("BN_filter_R/USGDP_updated.csv") if row.strip()]


def at(budget, when):
    budget._now = lambda: datetime.fromisoformat(when).replace(tzinfo=timezone.utc)
    return budget


class UsageBudgetTest(unittest.TestCase):
    def test_day_and_month_reset(self):
        budget = at(UsageBudget(100, 150), "2026-11-15T10:00")
        budget.record(100)
        self.assertIn("today", budget.check())
        self.assertIsNone(at(budget, "2026-11-16T00:00").check())
        budget.record(60)
        self.assertIn("month", budget.check())
        self.assertIsNone(at(budget, "2026-12-01T00:00").check())

    def test_instances_share_one_budget_and_it_survives_restarts(self):
        with tempfile.TemporaryDirectory() as folder:
            one = at(UsageBudget(100, 1000, folder, "one"), "2026-11-15T10:00")
            one.record(60)
            two = at(UsageBudget(100, 1000, folder, "two"), "2026-11-15T10:00")
            two.record(45)
            self.assertIn("today", two.check())
            restarted = at(UsageBudget(100, 1000, folder, "three"), "2026-11-15T10:00")
            self.assertEqual(restarted.snapshot()["day_seconds"], 105)

    def test_many_files_add_up_and_an_unreadable_one_is_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            for i in range(40):
                at(UsageBudget(1000, 1000, folder, f"instance-{i}"), "2026-11-15T10:00").record(i)
            with open(f"{folder}/broken.json", "w") as broken:
                broken.write("{")
            total = at(UsageBudget(1000, 1000, folder, "new"), "2026-11-15T10:00").snapshot()
            self.assertEqual(total["day_seconds"], sum(range(40)))


class RunSlotTest(unittest.TestCase):
    def test_gives_up_when_busy_and_recovers(self):
        slot = RunSlot(0.1, UsageBudget(0, 0))
        held, release = threading.Event(), threading.Event()

        def run():
            with slot.hold():
                held.set()
                release.wait()

        thread = threading.Thread(target=run)
        thread.start()
        held.wait()
        with self.assertRaises(RunSlotBusy), slot.hold():
            pass
        release.set()
        thread.join()
        with slot.hold():
            pass


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.client = main_api.app.test_client()
        main_api.rate_limiter = RateLimiter(2)
        main_api.usage = UsageBudget(1000, 1000)
        main_api.run_slot = RunSlot(0.1, main_api.usage)

    def post(self, forwarded="1.1.1.1"):
        return self.client.post(URL, json={"processed_y": SERIES},
                                headers={"X-Forwarded-For": forwarded, "Origin": "https://bnfiltering.com"})

    def test_limits_each_visitor(self):
        self.assertEqual([self.post().status_code for _ in range(3)], [200, 200, 429])
        self.assertEqual(self.post("1.1.1.1, 2.2.2.2").status_code, 200)
        # a made-up first address doesn't get around the limit
        refused = self.post("9.9.9.9, 1.1.1.1")
        self.assertEqual(refused.status_code, 429)
        self.assertIn("2 runs an hour", refused.json["error"])
        self.assertIn("Retry-After", refused.headers)
        self.assertEqual(refused.headers["Access-Control-Allow-Origin"], "https://bnfiltering.com")

    def test_counts_run_time_and_stops_at_the_budget(self):
        self.assertEqual(self.post().status_code, 200)
        self.assertGreater(main_api.usage._own["day_seconds"], 0)
        main_api.usage.record(1000)
        refused = self.post()
        self.assertEqual(refused.status_code, 503)
        self.assertIn("computing budget", refused.json["error"])

    def test_says_when_busy(self):
        with main_api.run_slot.hold():
            refused = self.post()
        self.assertEqual(refused.status_code, 503)
        self.assertIn("busy", refused.json["error"])

    def test_refuses_huge_requests(self):
        response = self.client.post(URL, data=b"0" * (1024 * 1024 + 1), content_type="application/json")
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
