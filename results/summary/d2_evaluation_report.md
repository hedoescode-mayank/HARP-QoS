# HARP-QoS D2 Classifier Evaluation Report

- Provenance label: `NO_D2_DATA_COLLECTED`
- Total sanitized flows: `0`
- Flows per class: `{}`
- Single sessions: `0` | Mixed sessions: `0`
- Ambiguous flows discarded: `0`
- Unseen app sessions: `0` | Unseen flows: `0` | B1 UNKNOWN rate on unseen: `None`
- Capture days (`UTC`): `[]` (2-day holdout satisfied: `False`)
- Target >=150 flows/class met: `False`
- **ML generalization gate (`ml_gate_valid`)**: `False`
- **Why ML evaluation is not yet valid:**
  - min class flow count is 0 (< 40 minimum required)
  - captured on 0 day(s) (< 2 required for two-day holdout)
  - only 0 unseen app session(s) tested (< 2 required)

## B0 (Port Baseline) vs B1 (Metadata-Only Rules)

| Window | Model | n | Coverage | INTERACTIVE_REALTIME Precision | Macro-F1 | Median Time-to-Decision (s) |
|---|---|---|---|---|---|---|
| Full flow | B0 (port) | 0 | 0.0 | None | None | - |
| Full flow | B1 (metadata) | 0 | 0.0 | None | None | - |
| N=20 | B0 (port) | 0 | 0.0 | None | None | None |
| N=20 | B1 (metadata) | 0 | 0.0 | None | None | None |
| N=50 | B0 (port) | 0 | 0.0 | None | None | None |
| N=50 | B1 (metadata) | 0 | 0.0 | None | None | None |
| N=100 | B0 (port) | 0 | 0.0 | None | None | None |
| N=100 | B1 (metadata) | 0 | 0.0 | None | None | None |

## Per-Session Extraction & Raw-File Purge Log

- No D2 sessions captured yet (`total_sanitized_flows = 0`).
