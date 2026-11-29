"""Tests for the virtual tracker.  Run:  py -m unittest discover -s device

The contract test reads fleet-stream's golden ping file (read-only) when it's next to this repo, so the
tracker can't drift from the format the ingest API will accept.
"""
import json, os, sys, time, unittest, uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import firmware
from firmware import Tracker

GOLDEN = os.environ.get('PING_GOLDEN') or os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'fleet-stream', 'internal', 'ping', 'testdata', 'ping_v1.json')


REAL_MONOTONIC = time.monotonic
SIM_CLOCK = [REAL_MONOTONIC() + 10_000.0]   # one simulated clock that only moves forward, ahead of real time


def run(tracker, seconds, dt=0.1):
    """Drive the firmware with simulated time instead of waiting in real time."""
    time.monotonic = lambda: SIM_CLOCK[0]
    try:
        for _ in range(int(seconds / dt)):
            SIM_CLOCK[0] += dt
            tracker.tick(dt)
    finally:
        time.monotonic = REAL_MONOTONIC


class FirmwareTest(unittest.TestCase):
    def setUp(self):
        self.batches = []
        self.t = Tracker(sink=lambda b: self.batches.append(b) or True, dead_zone=False)

    def test_boot_downloads_profile_attaches_and_uploads(self):
        self.t.control('power')
        run(self.t, 120)
        self.assertIsNotNone(self.t.esim.enabled, 'profile should have been downloaded')
        self.assertEqual(self.t.state, 'ATTACHED')
        self.assertTrue(self.t.fix)
        self.assertGreater(sum(map(len, self.batches)), 5)

    def test_no_coverage_buffers_then_flushes_without_loss(self):
        self.t.control('power')
        run(self.t, 60)
        self.t.control('coverage')            # tunnel
        run(self.t, 60)
        self.assertEqual(self.t.state, 'NO_SERVICE')
        held = len(self.t.buffer)
        self.assertGreater(held, 5)
        self.t.control('coverage')            # out of the tunnel
        run(self.t, 40)
        self.assertEqual(len(self.t.buffer), 0)
        ids = [p['event_id'] for b in self.batches for p in b]
        self.assertEqual(len(ids), len(set(ids)), 'no ping uploaded twice')
        self.assertEqual(self.t.recorded, len(ids) + len(self.t.buffer))

    def test_failed_upload_retries_same_event_ids(self):
        attempts = []
        self.t.sink = lambda b: attempts.append([p['event_id'] for p in b]) or len(attempts) > 1
        self.t.control('power')
        run(self.t, 70)
        self.assertGreaterEqual(len(attempts), 2)
        self.assertEqual(attempts[1][:len(attempts[0])], attempts[0], 'retry must resend the same event_ids first')

    def test_brownout(self):
        self.t.control('power')
        run(self.t, 30)
        self.t.control('drain')
        run(self.t, 600)
        self.assertEqual(self.t.state, 'BROWNOUT')
        self.assertFalse(self.t.powered)

    def test_ping_shape(self):
        self.t.control('power')
        run(self.t, 60)
        p = self.t.buffer[-1] if self.t.buffer else self.batches[-1][-1]
        self.assertEqual(uuid.UUID(p['event_id']).version, 7)
        self.assertTrue(p['recorded_at'].endswith('Z'))
        self.assertTrue(-90 <= p['lat'] <= 90 and -180 <= p['lon'] <= 180)


@unittest.skipUnless(os.path.isfile(GOLDEN), f'fleet-stream golden file not found at {GOLDEN}')
class ContractTest(unittest.TestCase):
    def test_same_fields_and_types_as_fleet_stream_golden_ping(self):
        golden = json.load(open(GOLDEN, encoding='utf-8'))
        t = Tracker(dead_zone=False)
        t.control('power')
        run(t, 60)
        ping = t.buffer[-1]
        self.assertEqual(set(ping), set(golden))
        for k, v in golden.items():
            self.assertIsInstance(ping[k], (int, float) if isinstance(v, (int, float)) else type(v), k)


if __name__ == '__main__':
    unittest.main()
