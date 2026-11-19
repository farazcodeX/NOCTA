import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Action } from '../../components/Action';
import { Field } from '../../components/Fields';
import { CollectionState } from '../discovery/Collection';
import {
  caseTransitions,
  titleCase,
  useStaff,
  useStaffCollection,
  uuid,
} from './data';
import {
  ActionDialog,
  ActionNotice,
  ActionSummary,
  dateInput,
  Evidence,
  Note,
  Queue,
  QueueTitle,
  readText,
  RecordPage,
  Select,
  short,
  StaffTime,
  StateLabel,
  target,
  useActionNotice,
  Value,
  Values,
} from './Workbench';

export function Cases() {
  return (
    <Queue
      title="Cases"
      label="cases"
      operation="staff_cases_list"
      description="Review the moderation queue and open a case to see its reports and actions."
    >
      {(record) => (
        <>
          <div className="staff-row-head">
            <QueueTitle id={record.id} label="Case" />
            <StateLabel state={record.state} />
          </div>
          <p>
            {titleCase(record.category)} · {titleCase(target(record)?.kind)} ·
            Revision {record.revision}
          </p>
          <p className="muted">
            <StaffTime value={record.created_at} /> ·{' '}
            {record.assignee
              ? `Assigned to ${short(record.assignee)}`
              : 'Unassigned'}
          </p>
        </>
      )}
    </Queue>
  );
}

export function CaseDetail() {
  return (
    <RecordPage
      title="Case details"
      queue="/staff/cases"
      queueLabel="Back to cases"
      operation="staff_cases_retrieve"
    >
      {(record, updating) => <CaseRecord record={record} updating={updating} />}
    </RecordPage>
  );
}

function CaseRecord({ record, updating }) {
  const { capabilities } = useStaff();
  const [dialog, setDialog] = useState(null);
  const [notice, feedback] = useActionNotice();
  const affected = target(record);
  const account = affected?.kind === 'account';
  const scope = account ? 'account' : 'content';
  const canEnforce = capabilities.has(
    account ? 'enforce_accounts' : 'enforce_content',
  );
  const actions =
    (account ? record.account_actions : record.content_actions) || [];
  const canIssue =
    canEnforce &&
    affected &&
    (record.category !== 'copyright' || capabilities.has('review_copyright'));
  return (
    <>
      <div className="staff-record">
        <section aria-label="Case summary">
          <div className="staff-row-head">
            <h2>Case {short(record.id)}</h2>
            <StateLabel state={record.state} />
          </div>
          <Values>
            <Value label="Case identifier">{record.id}</Value>
            <Value label="Category">{titleCase(record.category)}</Value>
            {affected && (
              <Value label={`${titleCase(affected.kind)} target`}>
                {affected.id}
              </Value>
            )}
            <Value label="Assignee">{record.assignee || 'Unassigned'}</Value>
            <Value label="Revision">{record.revision}</Value>
            <Value label="Created">
              <StaffTime value={record.created_at} />
            </Value>
            <Value label="Updated">
              <StaffTime value={record.updated_at} />
            </Value>
          </Values>
          {record.resolution && (
            <div className="staff-prose">
              <h3>Resolution</h3>
              <p>{record.resolution}</p>
            </div>
          )}
        </section>
        <section aria-label="Case actions">
          <h2>Case actions</h2>
          <div className="staff-controls">
            <Link to="history">View case history</Link>
            <Action
              tone="outline"
              disabled={updating}
              onClick={() => setDialog({ kind: 'transition' })}
            >
              Update case
            </Action>
            <Action
              tone="outline"
              disabled={updating}
              onClick={() => setDialog({ kind: 'link' })}
            >
              Link report
            </Action>
            {canIssue && (
              <Action
                tone="outline"
                disabled={updating}
                onClick={() => setDialog({ kind: 'enforce' })}
              >
                Apply enforcement
              </Action>
            )}
          </div>
          <ActionNotice notice={notice} />
        </section>
      </div>
      <section className="staff-section">
        <h2>Related reports</h2>
        {record.reports.length ? (
          <ul className="staff-rows">
            {record.reports.map((report) => (
              <li key={report.id}>
                <details>
                  <summary>
                    Report {short(report.id)} · {titleCase(report.reason)} ·{' '}
                    {titleCase(report.status)}
                  </summary>
                  <Values>
                    <Value label="Report identifier">{report.id}</Value>
                    <Value label="Submitted">
                      <StaffTime value={report.created_at} />
                    </Value>
                    <Value label="Details">{report.details}</Value>
                  </Values>
                </details>
              </li>
            ))}
          </ul>
        ) : (
          <p>No reports are linked to this case.</p>
        )}
      </section>
      <section className="staff-section">
        <h2>Enforcement history</h2>
        {actions.length ? (
          <ul className="staff-rows">
            {actions.map((action) => (
              <li key={action.id}>
                <div className="staff-row-head">
                  <h3>{actionLabel(action.kind)}</h3>
                  <StateLabel
                    state={
                      action.ended_at
                        ? 'ended'
                        : action.active
                          ? 'current'
                          : 'expired'
                    }
                  />
                </div>
                <Values>
                  <Value label="Action identifier">{action.id}</Value>
                  <Value label="Created">
                    <StaffTime value={action.created_at} />
                  </Value>
                  {action.expires_at && (
                    <Value label="Expires">
                      <StaffTime value={action.expires_at} />
                    </Value>
                  )}
                  {action.ended_at && (
                    <Value label="Ended">
                      <StaffTime value={action.ended_at} />
                    </Value>
                  )}
                </Values>
                {canEnforce && action.active && (
                  <Action
                    tone="outline"
                    disabled={updating}
                    onClick={() => setDialog({ kind: 'restore', action })}
                  >
                    Restore {actionLabel(action.kind).toLowerCase()}
                  </Action>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <p>No enforcement actions have been recorded.</p>
        )}
      </section>
      {dialog && (
        <CaseAction
          record={record}
          dialog={dialog}
          affected={affected}
          scope={scope}
          dismiss={() => setDialog(null)}
          feedback={feedback}
        />
      )}
    </>
  );
}

const accountKinds = [
  'warning',
  'suspend',
  'upload',
  'publish',
  'comment',
  'interaction',
];
const actionLabels = {
  warning: 'Account warning',
  suspend: 'Account suspension',
  upload: 'Upload restriction',
  publish: 'Publishing restriction',
  comment: 'Commenting restriction',
  interaction: 'Interaction restriction',
  hide: 'Hide content',
  quarantine: 'Quarantine content',
  comments: 'Restrict track comments',
};
const actionLabel = (kind) => actionLabels[kind] || titleCase(kind);

const impacts = {
  warning:
    'A warning is recorded for the account and its capabilities remain available.',
  suspend:
    'Existing sessions are revoked and normal access is blocked. The user must sign in again after access is restored.',
  upload: 'The account loses access to covered upload operations.',
  publish: 'The account loses access to covered publishing operations.',
  comment: 'The account loses access to covered commenting operations.',
  interaction:
    'The account loses access to covered social and editing operations.',
  hide: 'The target is hidden from public surfaces covered by moderation policy.',
  quarantine: 'Access to the target is restricted and evidence is retained.',
  comments: 'Covered commenting operations on this track are restricted.',
};

function CaseAction({ record, dialog, affected, scope, dismiss, feedback }) {
  const [next, setNext] = useState('');
  const [assignment, setAssignment] = useState('keep');
  const base = { id: record.id, revision: record.revision, dismiss, feedback };
  const make = (values) => ({ ...values, revision: record.revision });
  const summary = (payload, children) => (
    <ActionSummary>
      <Values>
        {affected && (
          <Value label={`${titleCase(affected.kind)} target`}>
            {affected.id}
          </Value>
        )}
        <Value label="Case revision">{payload.revision}</Value>
        {children}
      </Values>
    </ActionSummary>
  );
  if (dialog.kind === 'transition') {
    const noteRequired =
      !!next &&
      (['resolved', 'dismissed'].includes(next) ||
        ['resolved', 'dismissed'].includes(record.state));
    return (
      <ActionDialog
        {...base}
        heading="Update case"
        operation="staff_cases_transition_create"
        validation="Review the state, assignee, note and evidence references."
        build={(fields) => {
          const note = readText(fields, 'note');
          const assignee = readText(fields, 'assignee');
          const evidence = readText(fields, 'evidence')
            .split(/\r?\n/)
            .map((line) => line.trim())
            .filter(Boolean);
          if (!next && assignment === 'keep' && !note)
            throw new Error('Choose a change or enter a note.');
          if (noteRequired && !note)
            throw new Error('Enter a resolution or reopening reason.');
          if (assignment === 'assign' && !uuid.test(assignee))
            throw new Error('Enter a staff account UUID.');
          if (
            evidence.length > 10 ||
            evidence.some((url) => !validEvidence(url))
          )
            throw new Error(
              'Enter up to 10 HTTP or HTTPS references of up to 1,000 characters each.',
            );
          return make({
            ...(next && { state: next }),
            ...(note && { note }),
            ...(assignment !== 'keep' && {
              assignee: assignment === 'assign' ? assignee : null,
            }),
            ...(evidence.length && { evidence_references: evidence }),
          });
        }}
        summarize={(payload) =>
          summary(
            payload,
            <>
              <Value label="State">
                {payload.state && titleCase(payload.state)}
              </Value>
              {Object.hasOwn(payload, 'assignee') && (
                <Value label="Assignee">
                  {payload.assignee || 'Unassigned'}
                </Value>
              )}
              <Value label="Note">{payload.note}</Value>
              {payload.evidence_references && (
                <Value label="Evidence references">
                  <Evidence
                    title={false}
                    values={payload.evidence_references}
                  />
                </Value>
              )}
            </>,
          )
        }
      >
        <Select
          label="State change"
          value={next}
          onChange={(event) => setNext(event.target.value)}
        >
          <option value="">Keep {titleCase(record.state).toLowerCase()}</option>
          {(caseTransitions[record.state] || []).map((state) => (
            <option key={state} value={state}>
              {titleCase(state)}
            </option>
          ))}
        </Select>
        <Select
          label="Assignment"
          value={assignment}
          onChange={(event) => setAssignment(event.target.value)}
        >
          <option value="keep">Keep current assignment</option>
          <option value="assign">Assign a moderator</option>
          <option value="clear">Unassign</option>
        </Select>
        {assignment === 'assign' && (
          <Field
            label="Moderator account UUID"
            name="assignee"
            maxLength={36}
            required
          />
        )}
        <Note required={noteRequired} />
        <Note
          name="evidence"
          label="Evidence references, one URL per line"
          maxLength={10019}
        />
      </ActionDialog>
    );
  }
  if (dialog.kind === 'link')
    return (
      <ActionDialog
        {...base}
        heading="Link report"
        operation="staff_cases_link_report_create"
        validation="Check the report ID and confirm its target and category match this case."
        build={(fields) => {
          const report = readText(fields, 'report');
          const reason = readText(fields, 'reason');
          if (!uuid.test(report) || !reason)
            throw new Error('Enter a report UUID and reason.');
          return make({ report, reason });
        }}
        summarize={(payload) =>
          summary(
            payload,
            <>
              <Value label="Report identifier">{payload.report}</Value>
              <Value label="Reason">{payload.reason}</Value>
            </>,
          )
        }
      >
        <p>The report must concern the same target and category.</p>
        <Field label="Report UUID" name="report" maxLength={36} required />
        <Note label="Reason" name="reason" maxLength={1000} required />
      </ActionDialog>
    );
  const restoring = dialog.kind === 'restore';
  const kinds =
    scope === 'account'
      ? accountKinds
      : affected.kind === 'track'
        ? ['hide', 'quarantine', 'comments']
        : ['hide', 'quarantine'];
  return (
    <ActionDialog
      {...base}
      heading={restoring ? 'Restore enforcement' : 'Apply enforcement'}
      operation={
        restoring ? 'staff_cases_restore_create' : 'staff_cases_enforce_create'
      }
      validation="Check the action, target, expiry and review state."
      danger={!restoring}
      build={(fields) => {
        const reason = readText(fields, 'reason');
        if (!reason) throw new Error('Enter a reason for the action.');
        return make(
          restoring
            ? { scope, reason, action: dialog.action.id, confirm: true }
            : {
                scope,
                reason,
                kind: readText(fields, 'kind'),
                expires_at: dateInput(readText(fields, 'expires_at')),
                confirm: true,
              },
        );
      }}
      summarize={(payload) =>
        summary(
          payload,
          <>
            <Value label="Scope">{titleCase(payload.scope)}</Value>
            <Value label="Action">
              {actionLabel(restoring ? dialog.action.kind : payload.kind)}
            </Value>
            <Value label="Action identifier">{payload.action}</Value>
            <Value label="Reason">{payload.reason}</Value>
            {!restoring && (
              <Value label="Expires">
                {payload.expires_at ? (
                  <StaffTime value={payload.expires_at} />
                ) : (
                  'No expiry'
                )}
              </Value>
            )}
            <Value label="Impact">
              {restoring
                ? 'This ends the selected action. Other restrictions continue to apply. Previously revoked sessions remain revoked.'
                : impacts[payload.kind]}
            </Value>
          </>,
        )
      }
    >
      {restoring ? (
        <p>
          Restore {actionLabel(dialog.action.kind).toLowerCase()} ·{' '}
          {dialog.action.id}
        </p>
      ) : (
        <>
          <Select label="Enforcement action" name="kind" required>
            <option value="">Choose an action</option>
            {kinds.map((kind) => (
              <option key={kind} value={kind}>
                {actionLabel(kind)}
              </option>
            ))}
          </Select>
          <Field
            label="Expiry (local time)"
            name="expires_at"
            type="datetime-local"
          />
        </>
      )}
      <Note label="Reason" name="reason" required />
    </ActionDialog>
  );
}

function validEvidence(value) {
  if (value.length > 1000) return false;
  try {
    return ['http:', 'https:'].includes(new URL(value).protocol);
  } catch {
    return false;
  }
}

export function CaseHistory() {
  return (
    <RecordPage
      title="Case history"
      queue="/staff/cases"
      queueLabel="Back to cases"
      operation="staff_cases_retrieve"
    >
      {(record) => <History record={record} />}
    </RecordPage>
  );
}

function History({ record }) {
  const [ordering, setOrdering] = useState('');
  const history = useStaffCollection('staff_cases_history_list', {
    id: record.id,
    ordering,
  });
  return (
    <>
      <div className="staff-queue-tools">
        <Link to={`/staff/cases/${record.id}`}>
          Back to case {short(record.id)}
        </Link>
        <Select
          label="Order by"
          value={ordering}
          onChange={(event) => setOrdering(event.target.value)}
        >
          <option value="">Timeline order</option>
          <option value="-created_at">Newest first</option>
          <option value="created_at">Oldest first</option>
        </Select>
      </div>
      <CollectionState
        result={history}
        label="events"
        emptyMessage="This case has no recorded events."
      >
        <ol className="staff-rows staff-history">
          {history.items.map((event) => (
            <li key={event.id}>
              <CaseEvent event={event} category={record.category} />
            </li>
          ))}
        </ol>
      </CollectionState>
    </>
  );
}

const eventLabels = {
  'case.changed': 'Case updated',
  'report.created': 'Report submitted',
  'report.withdrawn': 'Report withdrawn',
  'report.linked': 'Report linked',
  'content.enforced': 'Content enforcement applied',
  'account.enforced': 'Account enforcement applied',
  'action.restored': 'Enforcement restored',
  'action.expired': 'Enforcement expired',
  'copyright.submitted': 'Copyright complaint submitted',
  'copyright.decision': 'Copyright decision recorded',
  'appeal.submitted': 'Appeal submitted',
  'appeal.reviewed': 'Appeal decision recorded',
};

const staffEvents = new Set([
  'case.changed',
  'report.linked',
  'content.enforced',
  'account.enforced',
  'action.restored',
  'copyright.decision',
  'appeal.reviewed',
]);

function CaseEvent({ event, category }) {
  const { capabilities } = useStaff();
  const detail = event.detail || {};
  const sensitiveNote =
    category === 'copyright' &&
    ['copyright.decision', 'appeal.reviewed'].includes(event.event) &&
    !capabilities.has('review_copyright');
  return (
    <>
      <div className="staff-row-head">
        <h3>{eventLabels[event.event] || event.event}</h3>
        <StaffTime value={event.created_at} />
      </div>
      <Values>
        <Value label="Resource">{event.target}</Value>
        {staffEvents.has(event.event) && (
          <Value label="Staff actor">{event.actor}</Value>
        )}
        <Value label="Recorded state">
          {detail.state && titleCase(detail.state)}
        </Value>
        {Object.hasOwn(detail, 'assignee') && (
          <Value label="Recorded assignee">
            {detail.assignee || 'Unassigned'}
          </Value>
        )}
        <Value label="Revision">{detail.revision}</Value>
        <Value label="Action kind">
          {detail.kind && actionLabel(detail.kind)}
        </Value>
        <Value label="Previous case">{detail.previous_case}</Value>
        {!sensitiveNote && <Value label="Note">{detail.note}</Value>}
        <Value label="Reason">{detail.reason}</Value>
        {Array.isArray(detail.evidence) && !!detail.evidence.length && (
          <Value label="Evidence">
            <Evidence title={false} values={detail.evidence} />
          </Value>
        )}
      </Values>
    </>
  );
}
