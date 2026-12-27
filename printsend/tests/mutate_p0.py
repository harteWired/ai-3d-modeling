"""Mutation check for P0: each safety property is broken in a scratch copy; the P0 suite must FAIL
for every mutant (a SURVIVOR = a test that cannot see its property). Run: python -m printsend.tests.mutate_p0"""
import shutil, subprocess, sys, tempfile
from pathlib import Path
SRC = Path(__file__).resolve().parents[1]
MUTANTS = {
 "M1 drop the approval-sha check":       ('    if approval.sha256 != job.sha256:\n        raise Refused("approval sha256 != job sha256: approval was for a different file")\n', ''),
 "M2 drop single-use consumption":       ('    store.consume_approval(job.job_id, job.sha256)', '    store.set_state(job.job_id, "SENDING")'),
 "M3 drop the predates-last-end check":  ('    if approval.approved_at <= last_end:', '    if False:'),
 "M4 fail-OPEN on unreadable fields":    ('        if k not in status or status[k] is None:\n            raise Refused', '        if False:\n            raise Refused'),
 "M5 RE-SEND when unconfirmed":          ('        time.sleep(poll_s)\n', '        time.sleep(poll_s)\n        transport.start(remote, job.job_id)\n'),
 "M6 add a pause verb":                  ('    def start(self, remote_name: str, job_id: str) -> None: raise NotImplementedError\n',
                                          '    def start(self, remote_name: str, job_id: str) -> None: raise NotImplementedError\n    def pause(self) -> None: raise NotImplementedError\n'),
 "M7 monitor gets the FULL transport":   ('        self._status = t.status\n', '        self._status = t.status\n        self.start = t.start\n'),
 "M8 drop the bed-clear attestation":    ('        if "bed" not in a["attestation"].lower() or "clear" not in a["attestation"].lower():', '        if False:'),
 "M9 allow a busy printer":              ('    if st in BUSY_STATES:\n        raise Refused', '    if False:\n        raise Refused'),
 "M10 ignore the loaded material":       ('    if str(status["tray_type"]).upper() != job.filament_type.upper():', '    if False:'),
 "M11 file-sha check skipped":           ('        if actual != self.sha256:', '        if False:'),
 "M12 no-monitor-record passes":         ('    if last_end is None:\n        raise Refused', '    if last_end is None:\n        return\n        raise Refused'),
 "M13 RealTransport becomes usable":     ('        raise Refused("RealTransport is not available', '        return\n        raise Refused("RealTransport is not available'),
 "M14 monitor stops alerting on PAUSE":  ('                self.alert(f"[printsend monitor] printer PAUSED', '                pass  # self.alert(f"[printsend monitor] printer PAUSED'),
}
survivors = []
for name, (old, new) in MUTANTS.items():
    d = Path(tempfile.mkdtemp(prefix='printsend-mut-')); shutil.rmtree(d, ignore_errors=True); shutil.copytree(SRC, d / 'printsend')
    core = d / 'printsend' / 'core.py'; s = core.read_text()
    if s.count(old) != 1:
        print(f"{name:40s} MUTATION DID NOT APPLY (count {s.count(old)})"); survivors.append(name + ' (not applied)'); continue
    core.write_text(s.replace(old, new))
    r = subprocess.run([sys.executable, '-m', 'unittest', 'printsend.tests.test_p0'], cwd=d, capture_output=True, text=True, timeout=300)
    last = [l for l in r.stderr.splitlines() if l.startswith(('FAILED', 'OK'))]
    killed = r.returncode != 0
    print(f"{name:40s} {'KILLED  ' if killed else 'SURVIVED'} {last[-1] if last else ''}")
    if not killed: survivors.append(name)
print("SURVIVORS:", survivors or "none")
sys.exit(1 if survivors else 0)
