# 06 Intent leases + API (code: src/harp_qos/lease.py done; api.py todo)
Profiles: interactive_realtime->Voice tin(25% threshold), streaming_priority->Video(50%), background->Bulk(6.25%),
default->Best-Effort(100%). Threshold = priority-sharing boundary, NOT a reservation.
Default scope = class (only that device's INTERACTIVE_REALTIME flows). scope=device promotes everything; label it.
Auth: role (admin/member/guest) separate from target device; member only own enrolled devices; guest none; MAC is
not identity: enrolment/DHCP + neighbour table. TTL 60-3600 s (default 900); max 2 concurrent per device; 3rd or
conflicting class -> HTTP 409 listing holders. Persist boot_id + monotonic deadline + wall expiry; same boot uses
monotonic; after reboot conservative wall remainder; backward/invalid time -> expire. Token: generated at install,
0600, outside repo, LAN-bound listener, rate limit, audit create/cancel/expire. Docs show EXAMPLE-NOT-A-REAL-TOKEN.
API: POST /v1/intents; GET /v1/intents; DELETE /v1/intents/{id}; POST /v1/flows/{flow_id}/correction (TTL override +
stores labelled metadata example; does NOT retrain online). S4: time-to-effect <=2 s, expiry +-1 s, restart mid-lease,
clock step, cancel during rollback; automated runs use 60 s TTL + one documented 15-minute real run.
