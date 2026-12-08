---
name: harp-error-triage
description: Use on any stack trace, tc/nft/ip error or odd kernel output in HARP-QoS; follows docs/11_ERROR_PLAYBOOK.md.
---
Capture command + stderr verbatim. Match the playbook. One hypothesis, one change, re-run. After 3 failed attempts write docs/KNOWN_ISSUES.md (symptom | tried | hypothesis) and ask the human. Never skip tests or loosen assertions.
