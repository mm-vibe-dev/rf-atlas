# Changelog

## 2.0.0rc1 — experimental prerelease

- Add delivery-based receiver health, stale-data rejection, one bounded monitor
  restart after cleanup, and compact acquisition/audio diagnostics.
- Fix concurrent monitor shutdown and inherited receiver-health status.
- Add bounded nonlinear CPU model training/inference while preserving the
  original ridge model, rejection gates, DSP default and opt-in AI behavior.
- Investigate real-reference abstention and optimize structural Welch processing
  without changing its numerical definition. Field ML generalization remains unmet.
- Add signed relative bit margins, timing/provenance records, bounded clock
  search and selected noncoherent GFSK/GMSK fixture paths.
- Add checksum-gated APRS numeric telemetry and two IQ-to-message regression
  pipelines. Preserve DMR FEC followed by mandatory CRC and privacy defaults.
- Add Start menu shortcut lifecycle support and updated release documentation.
- Receiver still delivers zero samples in this Windows VM. No stable release,
  new live decoding, two-hour endurance or verified physical live audio claim.

## 1.9.0rc1

Original public prerelease with optional synthetic ridge inference, finite
digital bit hypotheses, verified metadata viewer and checksummed distribution.
Its immutable tag and assets are retained. The current installer incorporates
the subsequent UTF-8 manifest retrieval fix.
