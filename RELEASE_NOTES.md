# RF Atlas 2.0.0rc2

**Experimental prerelease. Stable 2.0 gates are not met.**

Finite recording, doctor and floating-FFT survey fallback now use synchronous count-limited acquisition. The installed receiver utility could otherwise stream past the requested count. Exact sample counts remain mandatory. Direct links open the existing live monitor correctly.

A bounded validation runner now survives its launching terminal exiting, identifies its processes by creation identity, records heartbeats and exit results, supports cancellation and enforces deadlines with owned-child cleanup. It changes no service, driver, DLL, USB passthrough or VM setting. A reboot or physical disconnection can still interrupt it.

Fresh Windows RF validation passed: 21 synchronization/CRC-validated RDS groups from the live monitor and 35 from a bounded retained capture. A real Explore detection, trusted application-API capture, privacy-filtered storage, browser replay diagnostics, offline reanalysis and catalog reopen passed. This is a combined browser/API workflow, not an all-browser capture feature.

A separate WFM run completed 7,200.603 seconds with 14,747,238,400 delivered CU8 bytes at nominal 1.024 MS/s. There were zero timeouts, stalls, restarts, reported dropped IQ blocks or DSP overruns. Two host delivery gaps reached at most 209.296 ms. All measured polls had fresh delivery and non-silent PCM. The receiver lock, owned processes and local dashboard were independently confirmed released after completion.

This evidence covers one receiver setup. A short preview was user-confirmed as intelligible station audio; full-run speaker playback and all analog modes are not claimed. Broader field validation and useful independent real-RF ML generalization remain incomplete. DSP stays the default and AI stays off. The historical ML reference remains a regression set, with no threshold relaxation or field-model promotion.

Private recordings, identifiers, catalog data, model weights, hardware configuration and raw diagnostic logs are excluded from publication. Frame and identifier retention remain off by default. Existing rc1 and older release tags and artifacts are immutable. No stable release or PyPI availability is claimed.

See [measured scope](docs/discovery-2.0.md) and [validation runner](docs/receiver-validation.md).
