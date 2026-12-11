# RF Atlas 2.0.0rc1

**Experimental prerelease — stable 2.0 gates are not met.**

Delivery-based health now distinguishes opened hardware from fresh samples,
revokes stale status and allows one bounded monitor restart after owned-child
cleanup. Acquisition/audio diagnostics are integrated into the existing monitor.
Concurrent stop and inherited healthy-status races are fixed.

Digital diagnostics add signed relative bit margins, timing/provenance records,
bounded clock search and selected noncoherent GFSK/GMSK fixture paths. APRS
numeric telemetry parsing requires valid AX.25 structure and FCS and excludes
comments and arbitrary text. New AX.25/APRS and RDS tests exercise IQ through
integrity checks to structured message fields. DMR FEC still requires CRC.

An optional original nonlinear CPU model improved a frozen synthetic holdout
from 60.65% to 80.09% family accuracy with unchanged rejection gates. It abstained
on all 17 historical RF references. DSP remains the default and AI remains off.
The original ridge model is preserved and compatible. Optimized structural Welch
processing matches SciPy and fixes the observed incomplete-feature deadline
rejections, but real RF generalization remains unmet.

Earlier Windows VM probes returned zero data through standalone, wrapper,
managed-monitor and scheduled-spectrum paths. The latest bounded recheck reports
“No supported devices found” and again delivers zero bytes. Root cause is unestablished; no
driver, DLL, USB or VM changes were made. Physical endurance, fresh live protocol
reception and live listening remain blocked. Synthetic fixtures and hosted CI
cannot establish receiver recovery.

Explore, Signals and Settings remain the main navigation. Message fields and
advanced bit diagnostics stay within signal detail. Retention defaults remain
off. Windows scripts add desktop/Start menu shortcut lifecycle handling and the
UTF-8 manifest download fix. Private runtime files and immutable 1.9 assets are
preserved. No PyPI availability is claimed.

See [measured scope](https://github.com/mm-vibe-dev/rf-atlas/blob/main/docs/discovery-2.0.md)
and [documentation](https://mm-vibe-dev.github.io/rf-atlas/). Validate every download
against this release's SHA256SUMS. No private RF, database, local model weights,
credentials or private development ancestry are included.
