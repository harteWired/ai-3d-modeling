"""printsend — human-approved print-send to a LAN printer. PHASE P0: logic + MOCK ONLY.

Safety properties are STRUCTURAL where possible (approved in principle by the owner):

  * ONE printer verb. A Transport has exactly three methods: status() (read), upload() (write a file)
    and start() (begin printing an uploaded file). Nothing pauses, resumes, stops, homes or sends
    G-code; that code does not exist, so "never autonomously resume" holds by construction.
  * The MONITOR gets a ReadOnlyTransport exposing status() only.
  * No credential anywhere in this module. The real transport (P1+) reads its secret at runtime on
    the send host. In P0 it is a stub that refuses.
  * Approval is a RECORD bound to the job's sha256, single-use (enforced by a PRIMARY KEY inside an
    IMMEDIATE transaction), carrying a bed-clear attestation, and REFUSED if it predates the end of
    the previous print as recorded by the monitor.
  * Preflight is read-only and FAIL-CLOSED: any missing or unreadable field means refuse.
  * An ambiguous start (no confirmation) is marked UNKNOWN and alerted. It is NEVER re-sent, and a
    retry needs a NEW approval.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

STARTABLE_STATES = {"IDLE", "FINISH", "FAILED"}      # FINISH/FAILED: only with an approval that postdates the end
BUSY_STATES = {"PREPARE", "RUNNING", "PAUSE", "SLICING"}
STARTED_STATES = {"PREPARE", "RUNNING"}


class Refused(Exception):
    """A deliberate refusal. Nothing was sent to the printer."""


# ----------------------------------------------------------------- transports
class Transport:
    """The ENTIRE printer surface. Three verbs; adding a fourth is a design change, not a tweak."""

    def status(self) -> dict: raise NotImplementedError
    def upload(self, remote_name: str, data: bytes) -> int: raise NotImplementedError   # returns size read back
    def start(self, remote_name: str, job_id: str) -> None: raise NotImplementedError


class ReadOnlyTransport:
    """What the monitor gets: status() and nothing else."""

    def __init__(self, t: Transport):
        self._status = t.status

    def status(self) -> dict:
        return self._status()


class RealTransport(Transport):
    """P1+: FTPS upload + MQTT start on the LAN. NOT IMPLEMENTED in P0 by design: P0 must not be able to
    reach a printer. Built only after the owner's explicit OK for P1."""

    def __init__(self, *_, **__):
        raise Refused("RealTransport is not available: P1 (anything touching the printer) is not approved")


class MockPrinter(Transport):
    """A scriptable stand-in for the printer, for P0 only."""

    def __init__(self, state="IDLE", tray_type="PLA", hms=(), drop_start_ack=False):
        self.state = {"gcode_state": state, "subtask_name": "", "tray_type": tray_type, "hms": list(hms)}
        self.files: dict[str, bytes] = {}
        self.calls: list[tuple] = []
        self.drop_start_ack = drop_start_ack     # simulate "start sent, but nothing confirms it"

    def status(self) -> dict:
        self.calls.append(("status",))
        return dict(self.state)

    def upload(self, remote_name, data):
        self.calls.append(("upload", remote_name, len(data)))
        self.files[remote_name] = bytes(data)
        return len(self.files[remote_name])

    def start(self, remote_name, job_id):
        self.calls.append(("start", remote_name, job_id))
        if remote_name not in self.files:
            raise RuntimeError("start of a file that was never uploaded")
        if not self.drop_start_ack:
            self.state.update(gcode_state="PREPARE", subtask_name=job_id)

    def starts(self):
        return [c for c in self.calls if c[0] == "start"]


# ----------------------------------------------------------------- records
def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass(frozen=True)
class Job:
    job_id: str
    sha256: str
    filename: str
    filament_type: str
    bundle_dir: Path

    @staticmethod
    def load(bundle_dir: Path) -> "Job":
        j = json.loads((bundle_dir / "job.json").read_text())
        for k in ("job_id", "sha256", "filename", "filament_type"):
            if not j.get(k):
                raise Refused(f"job.json missing {k}")
        return Job(j["job_id"], j["sha256"], j["filename"], j["filament_type"], bundle_dir)

    def verified_bytes(self) -> bytes:
        p = self.bundle_dir / self.filename
        actual = sha256_file(p)
        if actual != self.sha256:
            raise Refused(f"file sha256 {actual[:12]} != job.json {self.sha256[:12]} (file changed after staging)")
        return p.read_bytes()


@dataclass(frozen=True)
class Approval:
    job_id: str
    sha256: str
    approved_by: str
    approved_at: float
    attestation: str

    @staticmethod
    def load(path: Path) -> "Approval":
        if not path.exists():
            raise Refused("no approval record for this job")
        a = json.loads(path.read_text())
        for k in ("job_id", "sha256", "approved_by", "approved_at", "attestation"):
            if a.get(k) in (None, ""):
                raise Refused(f"approval missing {k}")
        if "bed" not in a["attestation"].lower() or "clear" not in a["attestation"].lower():
            raise Refused("approval attestation does not state that the bed is clear")
        return Approval(a["job_id"], a["sha256"], a["approved_by"], float(a["approved_at"]), a["attestation"])


# ----------------------------------------------------------------- state store
class Store:
    """sqlite: job states, single-use approvals (PRIMARY KEY), and the monitor's last print-end time."""

    def __init__(self, path: Path):
        self.db = sqlite3.connect(str(path), isolation_level=None, timeout=10, check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (job_id TEXT PRIMARY KEY, state TEXT NOT NULL, updated_at REAL, note TEXT);
            CREATE TABLE IF NOT EXISTS approvals_used (job_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, used_at REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS printer (k TEXT PRIMARY KEY, v REAL);
        """)

    def stage(self, job_id: str):
        self.db.execute("INSERT OR IGNORE INTO jobs VALUES (?, 'STAGED', ?, '')", (job_id, time.time()))

    def state(self, job_id: str) -> Optional[str]:
        r = self.db.execute("SELECT state FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return r[0] if r else None

    def set_state(self, job_id: str, state: str, note: str = ""):
        self.db.execute("UPDATE jobs SET state=?, updated_at=?, note=? WHERE job_id=?", (state, time.time(), note, job_id))

    def consume_approval(self, job_id: str, sha: str) -> None:
        """ATOMIC: STAGED -> SENDING and mark the approval used. A second caller (retry, replay or a
        concurrent send) finds the PRIMARY KEY taken or the state no longer STAGED, and is refused."""
        try:
            self.db.execute("BEGIN IMMEDIATE")
            st = self.state(job_id)
            if st != "STAGED":
                raise Refused(f"job is {st}, not STAGED (already sent, or never staged)")
            self.db.execute("INSERT INTO approvals_used VALUES (?, ?, ?)", (job_id, sha, time.time()))
            self.db.execute("UPDATE jobs SET state='SENDING', updated_at=? WHERE job_id=?", (time.time(), job_id))
            self.db.execute("COMMIT")
        except sqlite3.IntegrityError:
            self.db.execute("ROLLBACK")
            raise Refused("approval already used (single-use)")
        except Refused:
            self.db.execute("ROLLBACK")
            raise

    def set_last_end(self, t: float):
        self.db.execute("INSERT OR REPLACE INTO printer VALUES ('last_end_at', ?)", (t,))

    def last_end(self) -> Optional[float]:
        r = self.db.execute("SELECT v FROM printer WHERE k='last_end_at'").fetchone()
        return r[0] if r else None


# ----------------------------------------------------------------- the send step
def preflight(status: dict, job: Job, approval: Approval, last_end: Optional[float]) -> None:
    """Read-only, fail-closed. Every field must be present and acceptable."""
    for k in ("gcode_state", "tray_type", "hms"):
        if k not in status or status[k] is None:
            raise Refused(f"preflight: printer field '{k}' unreadable: cannot confirm, so refusing")
    st = status["gcode_state"]
    if st in BUSY_STATES:
        raise Refused(f"preflight: printer is {st}")
    if st not in STARTABLE_STATES:
        raise Refused(f"preflight: unrecognised printer state {st!r}")
    if status["hms"]:
        raise Refused(f"preflight: printer reports errors {status['hms']}")
    if str(status["tray_type"]).upper() != job.filament_type.upper():
        raise Refused(f"preflight: loaded material {status['tray_type']} != job {job.filament_type}")
    if last_end is None:
        raise Refused("preflight: unknown when the last print ended (monitor has no record): cannot confirm the bed is clear")
    if approval.approved_at <= last_end:
        raise Refused("preflight: approval predates the end of the last print, so it cannot attest to a clear bed")


def send(job_dir: Path, approval_path: Path, transport: Transport, store: Store,
         alert: Callable[[str], None], confirm_polls: int = 5, poll_s: float = 0.0) -> str:
    """The ONLY path to the printer. Returns the final state; raises Refused (nothing sent) on any refusal."""
    job = Job.load(job_dir)
    data = job.verified_bytes()                                   # file == the staged sha
    approval = Approval.load(approval_path)
    if approval.job_id != job.job_id:
        raise Refused("approval is for a different job")
    if approval.sha256 != job.sha256:
        raise Refused("approval sha256 != job sha256: approval was for a different file")
    if store.state(job.job_id) != "STAGED":
        raise Refused(f"job is {store.state(job.job_id)}, not STAGED")
    preflight(transport.status(), job, approval, store.last_end())
    store.consume_approval(job.job_id, job.sha256)                # single-use, atomic; from here, NO re-send
    remote = f"{job.job_id}.gcode.3mf"
    try:
        size = transport.upload(remote, data)
        if size != len(data):
            store.set_state(job.job_id, "FAILED_UPLOAD", f"read-back {size} != {len(data)}")
            alert(f"[printsend] {job.job_id}: upload size mismatch; NOT started")
            return "FAILED_UPLOAD"
        transport.start(remote, job.job_id)
    except Exception as e:                                         # the start may or may not have reached the printer
        store.set_state(job.job_id, "UNKNOWN", f"error during send: {e!r}")
        alert(f"[printsend] {job.job_id}: send error ({e!r}); state UNKNOWN; NOT retrying. Check the printer.")
        return "UNKNOWN"
    for _ in range(confirm_polls):
        s = transport.status()
        if s.get("gcode_state") in STARTED_STATES and s.get("subtask_name") == job.job_id:
            store.set_state(job.job_id, "SENT")
            alert(f"[printsend] {job.job_id}: started ({s['gcode_state']})")
            return "SENT"
        time.sleep(poll_s)
    store.set_state(job.job_id, "UNKNOWN", "start not confirmed")
    alert(f"[printsend] {job.job_id}: start NOT confirmed; state UNKNOWN; NOT re-sending. Check the printer; a retry needs a NEW approval.")
    return "UNKNOWN"


# ----------------------------------------------------------------- the monitor (read-only)
class Monitor:
    """Watches status() and ALERTS. Holds a ReadOnlyTransport, so it cannot act on the printer."""

    def __init__(self, ro: ReadOnlyTransport, store: Store, alert: Callable[[str], None], silence_s: float = 300):
        self.ro, self.store, self.alert, self.silence_s = ro, store, alert, silence_s
        self.prev: Optional[str] = None
        self.last_ok = time.time()

    def startup(self):
        s = self.ro.status()
        self.prev = s.get("gcode_state")
        if self.prev not in BUSY_STATES:
            # Baseline: whatever is on the bed now, an approval must come AFTER the monitor first saw it.
            self.store.set_last_end(time.time())

    def tick(self, now: Optional[float] = None):
        now = time.time() if now is None else now
        try:
            s = self.ro.status()
        except Exception as e:
            if now - self.last_ok > self.silence_s:
                self.alert(f"[printsend monitor] printer status lost for {now - self.last_ok:.0f}s ({e!r})")
            return
        self.last_ok = now
        st = s.get("gcode_state")
        if s.get("hms"):
            self.alert(f"[printsend monitor] printer errors: {s['hms']}")
        if st != self.prev:
            if st in ("FINISH", "FAILED"):
                self.store.set_last_end(now)
                self.alert(f"[printsend monitor] print {st}: {s.get('subtask_name')}")
            elif st == "PAUSE":
                self.alert(f"[printsend monitor] printer PAUSED: {s.get('subtask_name')} (no automatic action taken)")
        self.prev = st
