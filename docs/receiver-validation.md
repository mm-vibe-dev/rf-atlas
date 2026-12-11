# Bounded live receiver validation

Run from the RF Atlas checkout using its Python environment and private hardware configuration:

```powershell
.venv\Scripts\python.exe -m rfatlas.validation start reports\my-private-run --seconds 7200 --frequency 100000000 --port 63043
.venv\Scripts\python.exe -m rfatlas.validation status reports\my-private-run
.venv\Scripts\python.exe -m rfatlas.validation stop reports\my-private-run
```

Choose a known local FM broadcast frequency and an unused report directory. Acquisition is receive only, WFM, 1.024 MS/s, positive manual gain 29.7 dB. Port zero selects an available loopback port. A specified port is also loopback only. The target is 60 to 7200 seconds. Driver, DLL, USB, VM and machine settings are never changed. Nothing is published or uploaded.

The Windows supervisor uses the base Python interpreter with only the standard library. It requests an independent process outside the launching terminal's job and fails visibly if the OS refuses. The live worker and its descendants stay in an owned kill-on-close job. Cancellation requests cooperative cleanup; a deadline allows 20 seconds of cleanup before terminating the owned job. This does not survive a Windows reboot, host shutdown or physical disconnection. It installs no service, scheduled task or autostart entry.

`supervisor.json` identifies the supervisor and worker by PID and OS creation identity and records a heartbeat. `status` reconciles that identity with the live OS. Missing processes without a final result are interrupted, and heartbeats older than 90 seconds are unresponsive. A leftover RUNNING file is insufficient evidence. `supervisor-result.json` records worker exit status and result presence, including abrupt exits and invalid results. `result.json` contains the worker's actual measurements and cleanup result. Supervisor COMPLETED only means the worker exited normally and produced a result; check `validation_passed` separately.

The worker polls fresh sample delivery, nominal-rate CU8 byte counts, timeouts, stalls, recovery attempts, dropped blocks, host delivery gaps, DSP deadlines and non-silent PCM. It uses an isolated catalog. IQ and PCM stay in bounded memory; no continuous recording is saved. Process CPU/RSS are available when optional psutil is installed. These measurements do not prove uninterrupted speaker playback, calibrated RF power, hardware timestamp continuity, all modes or protocol correctness. Live RDS and saved-recording replay require separate checks.

A passing run requires the entire requested span, fresh delivery, no failed delivery polls, no timeout/stall/restart, no reported dropped IQ, some non-silent PCM and a released receiver lock. Host scheduling gaps and DSP deadline overruns remain visible for review. Partial runs are never added together as a continuous endurance result. All report files and private captures should remain excluded from source publication.

Some managed Windows jobs, including the hosted CI environment observed for this candidate, deny process breakaway. The runner refuses independent launch there and records LAUNCH_FAILED; it never retries with weaker isolation. Tests probe actual host capability, check the real refusal journal and verify a permission error cannot start a fallback worker. Positive independent-lifecycle cases are skipped only for this verified Windows restriction. They run on the receiver VM and on Linux. A green hosted matrix is software evidence, not a new physical endurance result or a claim that every Windows job permits independent execution.
