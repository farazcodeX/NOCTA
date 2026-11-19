import {
  CaseLink,
  Queue,
  QueueTitle,
  RecordPage,
  StaffTime,
  Value,
  Values,
} from './Workbench';

export function AuditQueue() {
  return (
    <Queue
      title="Audit history"
      label="events"
      operation="staff_audit_list"
      sort
      description="Inspect the recorded history of staff and moderation activity."
    >
      {(event) => (
        <>
          <div className="staff-row-head">
            <QueueTitle id={event.id} label={event.event} />
            <StaffTime value={event.created_at} />
          </div>
          {event.target && <p className="muted">Resource {event.target}</p>}
        </>
      )}
    </Queue>
  );
}

export function AuditDetail() {
  return (
    <RecordPage
      title="Audit event"
      queue="/staff/audit"
      queueLabel="Back to audit history"
      operation="staff_audit_retrieve"
    >
      {(event) => (
        <section className="staff-section">
          <h2>{event.event}</h2>
          <Values>
            <Value label="Event identifier">{event.id}</Value>
            <Value label="Actor">{event.actor || 'Not recorded'}</Value>
            <Value label="Case">
              {event.case && <CaseLink id={event.case} />}
            </Value>
            <Value label="Resource">{event.target}</Value>
            <Value label="Request identifier">{event.request_id}</Value>
            <Value label="Recorded">
              <StaffTime value={event.created_at} />
            </Value>
          </Values>
          {event.detail && !!Object.keys(event.detail).length && (
            <div className="staff-prose">
              <h3>Event metadata</h3>
              <pre>{JSON.stringify(event.detail, null, 2)}</pre>
            </div>
          )}
        </section>
      )}
    </RecordPage>
  );
}
