# Account email delivery

Registration creates the account. Verification, verification resend and password
reset use their existing explicit request endpoints. The API retains its generic
202 status and response body. An eligible public request creates a challenge and
one delivery row in the same PostgreSQL transaction. Requests for the same
account and purpose within one minute coalesce. A public resend leaves any earlier
live link usable through its original expiry. A successful confirmation consumes
all outstanding challenges for that purpose. Registration and challenge requests
make no SMTP calls. Known
and unknown requests still do different database work, so this is not a
constant-time enumeration guarantee.

The worker reads the existing challenge and account. It checks expiry, account
eligibility, consumption and the token digest before opening delivery and again
before handoff. Superseded or otherwise invalid deliveries are cancelled. The
outbox stores a challenge reference and delivery state. It stores no recipient,
body, URL or plaintext token. The worker re-derives the token with a
purpose-separated HMAC keyed by Django's `DJANGO_SECRET_KEY`, bound to the challenge,
purpose, user and email. It checks the existing SHA-256 digest before sending.
Older challenge rows are left intact and their issued tokens still validate.
Rotate the secret with the expectation that queued tokens derived with the
previous key require a fresh request. The worker and web process must share the
same key. A challenge retains its original expiry and can be consumed only once.

Messages use the existing token-entry flow. They contain no generated URLs and
use no request host, forwarded header or request-derived origin. Verification
and reset have distinct subjects and instructions. Recipients can use any still
valid token for the purpose. After one succeeds, other tokens for that purpose
are invalid.

## Scheduling, retries and crash recovery

PostgreSQL uses partial indexes for due work and expired leases. Workers claim
one row at a time with `SELECT FOR UPDATE SKIP LOCKED`. The attempt number fences
completion and dispatch. Claiming and recording handoff intent are separate
committed transitions. There is no database lock held during SMTP.

- A delivery has at most four claims. Retry delays are 30, 60 and 120 seconds.
  The worker will not schedule a retry at or beyond the challenge expiry.
- Pre-handoff connection errors and explicit temporary SMTP rejections can be
  retried. A permanent SMTP rejection, terminal configuration failure, or
  exhausted definite failure ends the delivery and consumes its challenge.
- A five-minute lease covers the claim. Recovering an expired claim that never
  reached handoff uses the same retry budget and delay. An expired handoff lease,
  disconnect during handoff, or unknown backend result becomes **uncertain**.
  The worker never requeues that delivery automatically. The token remains
  usable if it was received and is still valid.
- A backend-confirmed handoff becomes **sent**. This means the backend accepted
  one message. SMTP cannot establish exactly-once inbox delivery. If a worker
  crashes after recording handoff intent, even a message that never reached SMTP
  may end up uncertain. This is the tradeoff for avoiding crash-driven duplicates.
  Explicit retries reuse the same Message-ID.

## Operator workflow

Apply migration `accounts.0003_accountemaildelivery` before starting the updated
web and email worker. Production Compose supervises `email-worker`, which uses
the same Django signing key and runtime role as web. Follow the
[release and SMTP network setup](PRODUCTION_DEPLOYMENT.md#smtp-network-and-supervision)
before enabling the email profile.

```sh
uv run python manage.py process_email
uv run python manage.py process_email --status
uv run python manage.py process_email --once
```

Run these from the authorized operational environment. Status reports aggregate
state counts, scheduled retries, oldest pending age, expired leases, recoveries
and the most recent recorded failure category per delivery in the last 24 hours.
It exposes no delivery IDs, addresses or message data. A recent failure can also
belong to a delivery that later succeeded. Application logs use fixed event
names and omit provider exceptions and message data. No public metrics endpoint
is added. The private `operations_status` command also reports worker heartbeat
age and liveness, due count and age, expired leases, recent terminal failures and
uncertain handoffs. Due age starts at the scheduled availability time. A heartbeat
or due delivery is considered stale after 120 seconds. A live worker can still
raise an old-queue or handoff alert.

After correcting a temporary outage, restart the worker or use `--once` to
recover one expired lease or process one due delivery. This honors the schedule,
attempt limit, fencing and challenge validation. For failed or uncertain work,
diagnose the aggregate category and use the normal verification/resend or reset
flow if the user still needs a message. Do not requeue a terminal row or revive
a challenge by editing the database. Include the email worker when quiescing
writers for restore and invalidate restored account challenges before reopening.
Delivery rows follow challenge retention through their cascading foreign key.

Development captures mail in private `var/mail/`. The worker creates it with
mode 0700 and rejects symlink or group/world-accessible capture directories.
Treat the files as sensitive and remove them when no longer needed. Tests use
the in-memory backend, a disposable private file mailbox for the browser suite,
and controlled SMTP failure injection.

Production still requires host SMTP egress policy, trusted SMTP TLS, securely
injected `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER` and
`EMAIL_HOST_PASSWORD`, and a provider-authorized `DEFAULT_FROM_EMAIL`.
Configure DNS for the sender as required by the provider, typically SPF, DKIM and
DMARC. Verify an authorized real inbox handoff and token use for both message
types before launch. Local verification does not establish SMTP deliverability
or production monitoring.

## Local verification

M46 adds a disposable loopback SMTP receiver that negotiates STARTTLS and
authenticates before accepting message data. The Django email worker sends
actual verification and password-reset messages to this receiver. The
regression checks temporary SMTP rejection and retry, Message-ID reuse,
one-time token consumption, certificate trust failure before handoff, and
redaction of private delivery data. It requires OpenSSL and disposable
PostgreSQL:

```bash
pytest -q tests/test_account_smtp.py tests/test_account_email_delivery.py \
  tests/test_email_release_integration.py
```

Production SMTP still requires a provider-authorized delivery test on the
target host and its scoped egress network.

The focused PostgreSQL run passed 105 tests across
`test_account_email_delivery.py`, `test_accounts.py`, `test_auth_accounts.py`,
and the weak-reset regression in `test_security.py`. The delivery tests use
separate PostgreSQL connections for lock and handoff contention. The real-auth
Chromium runner passed five tests against disposable Django/PostgreSQL and its
private file mailbox, covering verification, reset and session behavior.
Ruff, changed-browser-test ESLint/Prettier checks, Django database checks,
migration drift, checked-in API exports and strict OpenAPI validation passed.
