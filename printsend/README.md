# printsend: human-approved print-send to a LAN printer

The pipeline's last stage: a sliced, verified job goes to the printer **only** after a person approves
that exact file with the bed clear. Status: **P0 (mock printer, no network).** The real LAN transport
is a stub that refuses until the next phase is explicitly approved.

## Safety properties (enforced by structure and tests, not by convention)

- **One printer verb.** `Transport` has exactly `status` / `upload` / `start`. There's no pause,
  resume, stop or G-code, so the tool can never act on a running or failed print by itself.
- **The monitor is read-only:** it holds a `ReadOnlyTransport` (`status` only) and only raises alerts.
- **No credential in the pipeline.** The real transport (next phase) reads its secret at runtime,
  on the send host only.
- **The approval is a record**, bound to the job's sha256, **single-use** (a database primary key
  inside an immediate transaction), carrying a "bed is clear" attestation, and **refused if it
  predates the end of the last print** recorded by the monitor.
- **Preflight is fail-closed:** printer idle or finished, no errors, the loaded material matches the
  job. Anything unreadable means refuse.
- **No duplicates:** if a start can't be confirmed, the job is marked `UNKNOWN` and an alert goes out.
  It is **never** re-sent, and a retry needs a new approval.

## Verify

```bash
python -m unittest printsend.tests.test_p0 -v   # 22 tests: every refusal + happy path + structure
python -m printsend.tests.mutate_p0             # 14 mutants, one per safety property: ALL must be KILLED
```
Each refusal test also asserts the mock printer received **no upload and no start**.
