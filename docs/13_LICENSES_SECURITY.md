# 13 Licences and security
Maintain THIRD_PARTY.md (SPDX id, version, how used). cake-autorate GPL-2.0: run as separate reference process; no copied/modified code
unless compliance is reviewed. Datasets: record source, licence, terms; never redistribute against terms. Media for S3: openly licensed only.
Secrets: none in git; tokens 0600 outside repo; `.gitignore` covers *.token, .env, secrets/. Run a secret scan (e.g. `git grep -nE
'(token|secret|password)'`) before submission. Privacy: salted hashes for MAC/device IDs, local-only storage, 7-day retention for flow
summaries, no raw payload ever written, capture truncated at transport header.
