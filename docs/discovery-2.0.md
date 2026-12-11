# RF Atlas 2.0.0rc2: measured scope

This is an experimental prerelease. Stable 2.0 gates are not met.

## Receiver recovery evidence

The earlier rc1 receiver-unavailable and zero-sample results remain historical evidence. After a physical reconnection restored visibility, actual samples were received using the existing utilities and application. The installed native tool could stream past a finite `-n` count in asynchronous mode; finite recording, doctor and floating-FFT fallback acquisition now request synchronous reads and validate the exact byte count. No driver, DLL, USB passthrough or VM settings were changed.

A Windows VM WFM validation completed 7,200.603 seconds at nominal 1.024 MS/s, delivering 14,747,238,400 CU8 bytes. All 7,168 measured polls had fresh delivery and non-silent server PCM. There were zero timeouts, stalls, recovery attempts, reported dropped IQ blocks or DSP overruns. Two host delivery gaps occurred, maximum 209.296 ms; CU8 has no hardware timestamps. The worker and supervisor exited, the receiver lock was independently reacquired, no native acquisition process remained, and the validation dashboard closed. Maximum worker RSS was 137.83 MiB; mean process CPU was 21.70% on this VM.

Separate fresh-RF checks validated 21 RDS groups from the live monitor buffer and 35 groups from a bounded retained capture, requiring synchronization and CRC. A narrow Explore scan produced a real detection; application-API capture, privacy-filtered persistence, browser replay diagnostics, offline reanalysis and catalog reopen passed. The original catalog and recording checksum were preserved. These are one reception setup, not an independent multi-emitter benchmark. Private RF, identifiers, frequencies, device serials, configuration and raw logs are not distributed.

The user confirmed a short preview as intelligible station audio. This does not establish uninterrupted speaker/browser playback for the full run or live reception of every analog mode. AM, NFM, USB, LSB and CW retain their fixture validation; broader field, retuning and cancellation campaigns remain useful. Optional ML real-world generalization remains unmet.

The new [bounded validation runner](receiver-validation.md) records process identities, fresh heartbeats, worker exits and final cleanup. On Windows its independent guardian leaves the launching terminal's job; an owned child job retains cleanup. Earlier incomplete runs remain incomplete, including a Windows Update reboot and a separate unexplained worker disappearance. They are never summed into a continuous pass. The new successful run is separate evidence, not proof that every earlier cause was fixed. It cannot survive a reboot or physical USB interruption.

## Delivery and audio health

Monitor health distinguishes IDLE, OPENING, OPENED_UNVERIFIED, RECEIVING, STALLED,
RECOVERING and ERROR. Positive delivered CU8 bytes establish delivery; a process
start does not. Stale delivery revokes health. Recovery requires confirmed child
cleanup and ownership release, bounded cancellable backoff, and new delivered
samples. A successful synthetic-child restart is software evidence only.

Status includes bytes, last delivery, queue pressure, failures, stalls, restart
attempts and verified recoveries. CU8 sample duration uses the nominal rate;
host arrival spans are separate and are not hardware timestamps. Validated
spectrum CSV delivery is distinguished from raw IQ delivery. Survey process
activity alone remains unverified. Live monitor details show compact acquisition
and server audio-buffer health. Browser playback still requires Listen.

Generated tone regression covers AM, NFM, WFM, USB, LSB and CW, buffering,
squelch, volume, cancellation and receiver exclusion. It does not establish
physical reception, loudspeaker output or uninterrupted live audio.

## Optional CPU models and generalization

The original 1.9 JSON ridge model remains compatible. AI remains off by default;
DSP and integrity-verified protocol evidence retain their independent meanings.
An optional original random Fourier expansion with balanced ridge heads adds
nonlinear measured-feature interactions. It requires only NumPy/SciPy, bounded
non-executable JSON and a matching SHA256 sidecar. Inference runs in the existing
single-worker executor with one pending job; no GPU or downloaded checkpoint.

Train into a separate private runtime to preserve an existing model:

```text
rf-atlas ai-train --model-kind nonlinear
```

`RF_ATLAS_HOME` chooses that runtime before invocation. Training refuses to
overwrite an existing model. `--model-kind ridge` preserves the original default.
Do not replace a working model merely because a synthetic benchmark improves.

The 2.0 experiment froze source-group seeds 20110000/20120000/20199000 before
selection: 216 examples and 72 groups each for training, validation and holdout.
Six fixed bandwidth/regularization candidates were selected on validation only.
The score and margin gates remained .65 and .15. Holdout extraction followed the
selected model checksum freeze. One stochastic generator family is not an
independent real-emitter dataset.

| Family metric | Preserved 1.9 ridge | Selected nonlinear model |
|---|---:|---:|
| Synthetic holdout accuracy | 60.65% | 80.09% |
| Balanced accuracy | 66.67% | 76.48% |
| Macro F1 | 0.572 | 0.711 |
| Abstention | 45.37% | 27.31% |
| Accepted prediction accuracy | 83.05% | 89.17% |

These measurements use the same complete structural representation. They are
not comparable to field accuracy or a claim of calibrated probabilities.
Reproduce with `tools/benchmark_release20.py --baseline MODEL --output PRIVATE_DIR`.

The historical 17-reference regression contains 12 RDS/analog and five
DMR/digital captures in two conservative groups. It is not a new field holdout.
Originally all 12 analog cases exceeded the .2 s structural deadline; the five
digital references have fewer than four ADC counts at the amplitude percentile.
A bounded batched Welch implementation matches SciPy's periodic-Hann,
half-overlap, detrended two-sided density and eliminated those 12 deadline
rejections in this run. Completing features still leaves the original model
accepting just 1/17; the nonlinear candidate abstains on 17/17. DSP retains its
historical 12/17 result. Neither model is promoted for field generalization.
No real regression capture was used for training or threshold selection.

The private diagnostic includes all 28 feature distributions, standardized
shifts, ADC quality and separate gate/score outcomes. Better independently
labeled sessions and receiver conditions remain necessary. Quantized samples
are rejected rather than amplified into apparent information.

## Digital bits, framing and messages

Selected finite OOK, binary ASK, 2FSK, 4FSK, BPSK and QPSK paths remain bounded.
GFSK/GMSK now have selected noncoherent binary Gaussian-frequency-pulse fixture
coverage at BT .3/.5/.7. This is not an optimal coherent GMSK sequence detector or
support for every shaped waveform. QAM and arbitrary digital protocols remain
unsupported. Baud must be explicit or independently measured.

Five bounded clock hypotheses can search up to ±2500 ppm. An independent
2000 ppm BPSK fixture validates improvement over the fixed-clock hypothesis.
`demodulate ... --baud-tolerance-ppm 2000` enables the diagnostic search.
Outputs include hard bits, signed relative bit-distance margins, symbol indices,
source-sample centers, mapping, ambiguity, version and source checksum. Margins
are not log likelihoods. Polarity and PSK phase remain unresolved until framing.
All bit arrays are removed when frame retention is off.

DMR Golay/BPTC and mandatory post-correction CSBK CRC remain intact. Additional
FEC algorithms are not advertised without a specific implemented protocol need.
Existing RDS, AIS, ADS-B, AX.25 and optional rtl_433 adapters preserve their
selected scopes; installed external tools are not proof of decoding.

AX.25 UI/F0 now parses a strict APRS numeric `T#nnn` telemetry subset only after
valid address structure and FCS. Five 0–255 raw analog channels, eight digital
channel flags and sequence are exposed without inferred units. Comments,
arbitrary text, positions, parameter messages and MIC variants are excluded.
Specification: [APRS 1.0.1 chapter 13](https://www.aprs.org/doc/APRS101.PDF).
Both identifier-field and raw-frame retention remain independently opt-in.

Two complete deterministic pipelines exercise IQ→demodulation→frame integrity→
message fields: AX.25/APRS numeric telemetry and RDS program-service metadata.
Positive, offset, damaged-integrity, truncated and noise cases are covered.
Existing independent packet, RDS, DMR/FEC, AIS and ADS-B suites add timing,
polarity, corruption and supported correction cases. These are generated RF
fixtures, not fresh live verification. Candidate bits never become messages.

P25, NXDN, D-STAR, C4FM, M17, ACARS and UAT remain unsupported verification
targets. Optional DSD-FME consumes managed samples and cannot verify a protocol
from console labels alone. No encrypted content or voice transcription.

## Application, preservation and release

Explore, Signals and Settings remain the only main navigation choices.
Start Exploring, autonomous deep investigation, adaptive capture, history,
reanalysis caching, validated-evidence precedence and user retention controls
are preserved. Messages remain within signal detail; advanced diagnostics are
progressively disclosed. No additional setup or dashboard page is required.

Windows scripts now support desktop and Start menu shortcuts, preserve shortcuts
belonging to other installations, and remove only shortcuts targeting the
installation being removed. Upgrade/repair accept `-Shortcuts`. New scripts read
downloaded manifests as UTF-8; immutable 1.9 release assets remain unchanged.
Ubuntu supports installed wheels and Git source through pipx. Private runtime
files remain separate from application removal. PyPI availability is not claimed.

Release validation covers source and installed wheel on Windows and Ubuntu,
hardware-absent fixtures, browser startup, model contracts, privacy filtering,
FEC/CRC failures and lifecycle cancellation. Hosted CI cannot establish physical
receiver health. Only audited source, original synthetic generators, notices,
documentation and checksummed packages are eligible for publication through
the separate public Git history. Private captures, metadata, databases, model
files and local development ancestry are excluded.

Stable release remains blocked on stronger independently labeled RF generalization
evidence and broader field/playback validation. The measured WFM sample-delivery
and two-hour endurance gates above have passed.
