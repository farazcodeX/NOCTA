# Moderation audit

AuditEvent appends actor, case, event, target UUID, timestamp, request ID and
bounded structured decision metadata. Notes and evidence-reference URLs are
internal. Claimant contact fields, passwords, OTP seeds/codes, raw JWTs, request
bodies and media keys are not automatically copied into audit events. Staff must
not paste credentials or unnecessary personal data into notes/recovery reasons.

Application save/delete reject edits; PostgreSQL triggers reject UPDATE/DELETE on
both new AuditEvent and historical ModerationAction, including ORM queryset
operations. API has only list/detail for read_audit; Admin is read-only. Foreign
keys use PROTECT to preserve actor/case provenance. Existing legacy actions are
retained; the migration links old reports to new cases without fabricated actors.
Transaction rollback also rolls back the mutation's audit event.

A database owner can disable triggers, TRUNCATE tables or alter backups. Production
must separate migration ownership from runtime DML roles, deny TRUNCATE/DDL and
maintain protected backups/log export. This is not externally notarized or
cryptographically tamper-proof storage. Request correlation uses existing generated
request IDs; ordinary logs retain existing credential-safe formatting. No independent
penetration test or security certification is claimed.
