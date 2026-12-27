"""P0 — prove every safety property against a MOCK printer. No network, no credential, no printer.

Every REFUSAL test also asserts the printer saw NO upload and NO start: a refusal that still touched
the printer is the worst kind of pass.
"""
import hashlib
import inspect
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from printsend import core as C


class P0(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="printsend-p0-"))
        self.alerts = []
        self.store = C.Store(self.tmp / "state.db")
        self.printer = C.MockPrinter()
        self.monitor = C.Monitor(C.ReadOnlyTransport(self.printer), self.store, self.alerts.append)
        self.monitor.startup()                      # records the baseline "last end" = now
        time.sleep(0.01)
        self.job_dir = self.make_job("job-A", b"gcode-3mf-bytes-A")

    # -- helpers
    def make_job(self, job_id, payload, filament="PLA"):
        d = self.tmp / job_id
        d.mkdir()
        (d / f"{job_id}.gcode.3mf").write_bytes(payload)
        (d / "job.json").write_text(json.dumps({
            "job_id": job_id, "sha256": hashlib.sha256(payload).hexdigest(),
            "filename": f"{job_id}.gcode.3mf", "filament_type": filament}))
        self.store.stage(job_id)
        return d

    def approve(self, job_id, sha=None, at=None, attestation="Bed is clear — print it (PLA)", name=None):
        if sha is None:
            sha = json.loads((self.tmp / job_id / "job.json").read_text())["sha256"]
        p = self.tmp / (name or f"{job_id}.approval.json")
        p.write_text(json.dumps({"job_id": job_id, "sha256": sha, "approved_by": "matt",
                                 "approved_at": time.time() if at is None else at, "attestation": attestation}))
        return p

    def send(self, job_dir=None, approval=None, **kw):
        return C.send(job_dir or self.job_dir, approval or (self.tmp / "job-A.approval.json"),
                      self.printer, self.store, self.alerts.append, **kw)

    def assertNothingSent(self):
        acts = [c for c in self.printer.calls if c[0] in ("upload", "start")]
        self.assertEqual(acts, [], f"printer was touched despite refusal: {acts}")

    def assertRefused(self, fragment, **kw):
        with self.assertRaises(C.Refused) as cm:
            self.send(**kw)
        self.assertIn(fragment, str(cm.exception))
        self.assertNothingSent()

    # -- happy path (the positive control every refusal is measured against)
    def test_happy_path_sends_exactly_once(self):
        self.approve("job-A")
        self.assertEqual(self.send(), "SENT")
        self.assertEqual(len(self.printer.starts()), 1)
        self.assertEqual([c for c in self.printer.calls if c[0] == "upload"][0][1], "job-A.gcode.3mf")
        self.assertEqual(self.store.state("job-A"), "SENT")
        self.assertTrue(any("started" in a for a in self.alerts))

    # -- approval gate
    def test_no_approval_refused(self):
        self.assertRefused("no approval record")

    def test_approval_for_a_different_file_refused(self):
        self.approve("job-A", sha="0" * 64)
        self.assertRefused("different file")

    def test_approval_for_a_different_job_refused(self):
        other = self.make_job("job-B", b"other")
        p = self.approve("job-B", name="job-A.approval.json")
        self.assertRefused("different job")

    def test_file_changed_after_staging_refused(self):
        self.approve("job-A")
        (self.job_dir / "job-A.gcode.3mf").write_bytes(b"TAMPERED")
        self.assertRefused("file changed after staging")

    def test_attestation_must_state_bed_clear(self):
        self.approve("job-A", attestation="go ahead")
        self.assertRefused("bed is clear")

    def test_approval_predating_last_print_end_refused(self):
        stale = time.time() - 60                    # approved BEFORE the monitor's last-end record
        self.approve("job-A", at=stale)
        self.assertRefused("predates the end of the last print")

    def test_approval_before_a_newly_finished_print_refused(self):
        self.approve("job-A")                       # approved now ...
        time.sleep(0.01)
        self.printer.state["gcode_state"] = "RUNNING"; self.monitor.tick()
        self.printer.state["gcode_state"] = "FINISH"; self.monitor.tick()   # ... then a print ended AFTER it
        self.assertRefused("predates the end of the last print")

    def test_no_monitor_record_refused(self):
        fresh = C.Store(self.tmp / "fresh.db"); fresh.stage("job-A")
        self.approve("job-A")
        with self.assertRaises(C.Refused) as cm:
            C.send(self.job_dir, self.tmp / "job-A.approval.json", self.printer, fresh, self.alerts.append)
        self.assertIn("monitor has no record", str(cm.exception))
        self.assertNothingSent()

    # -- preflight (fail-closed)
    def test_printer_busy_refused(self):
        self.approve("job-A")
        for st in ("RUNNING", "PREPARE", "PAUSE"):
            self.printer.state["gcode_state"] = st
            self.assertRefused(f"printer is {st}")

    def test_printer_errors_refused(self):
        self.approve("job-A")
        self.printer.state["hms"] = ["0300_0100_0001_0001"]
        self.assertRefused("reports errors")

    def test_wrong_material_refused(self):
        self.approve("job-A")
        self.printer.state["tray_type"] = "PETG"
        self.assertRefused("loaded material PETG != job PLA")

    def test_unreadable_field_refused(self):
        self.approve("job-A")
        for k in ("gcode_state", "tray_type", "hms"):
            saved = self.printer.state.pop(k)
            self.assertRefused(f"'{k}' unreadable")
            self.printer.state[k] = saved

    def test_unrecognised_state_refused(self):
        self.approve("job-A")
        self.printer.state["gcode_state"] = "SOMETHING_NEW"
        self.assertRefused("unrecognised printer state")

    # -- no duplicates
    def test_second_send_refused_after_success(self):
        self.approve("job-A")
        self.assertEqual(self.send(), "SENT")
        self.printer.state["gcode_state"] = "FINISH"            # even with the printer idle again
        with self.assertRaises(C.Refused):
            self.send()
        self.assertEqual(len(self.printer.starts()), 1)

    def test_concurrent_sends_start_exactly_once(self):
        self.approve("job-A")
        results, errors = [], []
        def go():
            try:
                results.append(C.send(self.job_dir, self.tmp / "job-A.approval.json", self.printer,
                                      C.Store(self.tmp / "state.db"), self.alerts.append))
            except C.Refused as e:
                errors.append(str(e))
        ts = [threading.Thread(target=go) for _ in range(8)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(len(self.printer.starts()), 1, f"starts={self.printer.starts()} errors={errors}")
        self.assertEqual(results.count("SENT"), 1)
        self.assertEqual(len(errors), 7)

    def test_ambiguous_start_is_UNKNOWN_and_never_resent(self):
        self.printer.drop_start_ack = True
        self.approve("job-A")
        self.assertEqual(self.send(confirm_polls=3), "UNKNOWN")
        self.assertTrue(any("NOT re-sending" in a for a in self.alerts))
        with self.assertRaises(C.Refused):
            self.send()                                         # a retry with the SAME approval: refused
        self.assertEqual(len(self.printer.starts()), 1)

    # -- structure
    def test_transport_has_exactly_three_verbs(self):
        verbs = {n for n, _ in inspect.getmembers(C.Transport, inspect.isfunction) if not n.startswith("_")}
        self.assertEqual(verbs, {"status", "upload", "start"})
        src = inspect.getsource(C).lower()
        for forbidden in ("def pause", "def resume", "def stop", "def gcode", "def home", "send_gcode"):
            self.assertNotIn(forbidden, src)

    def test_monitor_is_read_only(self):
        ro = C.ReadOnlyTransport(self.printer)
        self.assertEqual({n for n in dir(ro) if not n.startswith("_")}, {"status"})
        self.assertFalse(hasattr(self.monitor.ro, "start") or hasattr(self.monitor.ro, "upload"))

    def test_real_transport_refuses_in_p0(self):
        with self.assertRaises(C.Refused) as cm:
            C.RealTransport("anything")
        self.assertIn("P1", str(cm.exception))

    def test_monitor_alerts_and_never_acts(self):
        self.printer.state.update(gcode_state="RUNNING", subtask_name="job-A"); self.monitor.tick()
        self.printer.state["gcode_state"] = "PAUSE"; self.monitor.tick()
        self.printer.state["hms"] = ["E1"]; self.monitor.tick()
        self.printer.state.update(gcode_state="FINISH", hms=[]); self.monitor.tick()
        joined = " | ".join(self.alerts)
        for frag in ("PAUSED", "no automatic action", "errors", "FINISH"):
            self.assertIn(frag, joined)
        self.assertNothingSent()

    def test_monitor_alerts_on_silence(self):
        class Dead:
            def status(self): raise TimeoutError("no reply")
        m = C.Monitor(C.ReadOnlyTransport(Dead()), self.store, self.alerts.append, silence_s=10)
        m.last_ok = 0
        m.tick(now=100)
        self.assertTrue(any("status lost" in a for a in self.alerts))


if __name__ == "__main__":
    unittest.main(verbosity=2)
