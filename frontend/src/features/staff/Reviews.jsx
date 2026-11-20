import { useState } from 'react';
import { Action } from '../../components/Action';
import { Field } from '../../components/Fields';
import { copyrightTransitions, titleCase, useStaff } from './data';
import {
  ActionDialog,
  ActionNotice,
  ActionSummary,
  CaseLink,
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
  useActionNotice,
  Value,
  Values,
} from './Workbench';

export function CopyrightQueue() {
  return (
    <Queue
      title="Copyright"
      label="complaints"
      operation="staff_copyright_list"
      sort
      description="Review formal rights complaints and their current stage."
    >
      {(record) => (
        <>
          <div className="staff-row-head">
            <QueueTitle id={record.id} label="Complaint" />
            <StateLabel state={record.state} />
          </div>
          <p>{record.work || 'Work unspecified'}</p>
          <p className="muted">
            <StaffTime value={record.created_at} />
          </p>
        </>
      )}
    </Queue>
  );
}

export function CopyrightDetail() {
  return (
    <RecordPage
      title="Copyright complaint"
      queue="/staff/copyright"
      queueLabel="Back to copyright"
      operation="staff_copyright_retrieve"
    >
      {(record, updating) => (
        <CopyrightRecord record={record} updating={updating} />
      )}
    </RecordPage>
  );
}

function CopyrightRecord({ record, updating }) {
  const [open, setOpen] = useState(false);
  const [notice, feedback] = useActionNotice();
  const outcomes = copyrightTransitions[record.state] || [];
  return (
    <>
      <div className="staff-record">
        <section aria-label="Complaint summary">
          <div className="staff-row-head">
            <h2>Complaint {short(record.id)}</h2>
            <StateLabel state={record.state} />
          </div>
          <Values>
            <Value label="Complaint identifier">{record.id}</Value>
            <Value label="Case">
              <CaseLink id={record.case} />
            </Value>
            <Value label="Case revision">{record.revision}</Value>
            <Value label="Track">{record.track}</Value>
            <Value label="Submitted">
              <StaffTime value={record.created_at} />
            </Value>
          </Values>
        </section>
        <section aria-label="Copyright decisions">
          <h2>Review action</h2>
          <p>
            Acceptance records a decision. Content restrictions require a
            separate confirmed enforcement action on the case.
          </p>
          {outcomes.length > 0 && (
            <Action
              tone="outline"
              disabled={updating}
              onClick={() => setOpen(true)}
            >
              Record copyright decision
            </Action>
          )}
          <ActionNotice notice={notice} />
        </section>
      </div>
      <section className="staff-section">
        <h2>Claimant and work</h2>
        <Values>
          <Value label="Claimant">{record.claimant_name}</Value>
          <Value label="Claimant account">{record.claimant}</Value>
          <Value label="Contact email">{record.contact_email}</Value>
          <Value label="Rights holder">{record.rights_holder}</Value>
          <Value label="Work">{record.work}</Value>
          <Value label="Description">{record.description}</Value>
          <Value label="Signature">{record.signature}</Value>
        </Values>
        {!!Object.keys(record.declarations || {}).length && (
          <>
            <h3>Declarations</h3>
            <Values>
              {Object.entries(record.declarations).map(([key, accepted]) => (
                <Value key={key} label={titleCase(key)}>
                  {accepted === true ? 'Acknowledged' : 'Unacknowledged'}
                </Value>
              ))}
            </Values>
          </>
        )}
        <Evidence values={record.evidence_references} />
      </section>
      {open && (
        <DecisionDialog
          heading="Copyright decision"
          operation="staff_copyright_decide_create"
          record={record}
          revision={record.revision}
          outcomes={outcomes}
          dismiss={() => setOpen(false)}
          feedback={feedback}
          policy="Acceptance records the decision. A separate authorized case action is required to restrict content."
        />
      )}
    </>
  );
}

export function AppealsQueue() {
  return (
    <Queue
      title="Appeals"
      label="appeals"
      operation="staff_appeals_list"
      sort
      description="Review challenges to account and content enforcement."
    >
      {(record) => (
        <>
          <div className="staff-row-head">
            <QueueTitle id={record.id} label="Appeal" />
            <StateLabel state={record.state} />
          </div>
          <p>
            {record.account_action ? 'Account action' : 'Content action'} ·{' '}
            {short(record.account_action || record.content_action)}
          </p>
          <p className="muted">
            <StaffTime value={record.created_at} />
          </p>
        </>
      )}
    </Queue>
  );
}

export function AppealDetail() {
  return (
    <RecordPage
      title="Appeal details"
      queue="/staff/appeals"
      queueLabel="Back to appeals"
      operation="staff_appeals_retrieve"
    >
      {(record, updating) => (
        <AppealRecord record={record} updating={updating} />
      )}
    </RecordPage>
  );
}

const appealOutcomes = ['upheld', 'reversed', 'referred', 'modified'];
const appealImpacts = {
  upheld: 'The reviewed action continues under its existing terms.',
  reversed: 'The referenced action ends. Other restrictions continue to apply.',
  referred: 'The appeal remains open for further review.',
  modified:
    'The submitted expiry shortens or adds a time limit to the reviewed action.',
};

function AppealRecord({ record, updating }) {
  const [open, setOpen] = useState(false);
  const [notice, feedback] = useActionNotice();
  const { capabilities } = useStaff();
  const hasEnforcement = capabilities.has(
    record.account_action ? 'enforce_accounts' : 'enforce_content',
  );
  const canDecide =
    hasEnforcement &&
    (record.case?.category !== 'copyright' ||
      capabilities.has('review_copyright'));
  const reviewable = ['pending', 'referred'].includes(record.state);
  return (
    <>
      <div className="staff-record">
        <section aria-label="Appeal summary">
          <div className="staff-row-head">
            <h2>Appeal {short(record.id)}</h2>
            <StateLabel state={record.state} />
          </div>
          <Values>
            <Value label="Appeal identifier">{record.id}</Value>
            <Value
              label={
                record.account_action ? 'Account action' : 'Content action'
              }
            >
              {record.account_action || record.content_action}
            </Value>
            <Value label="Action kind">{titleCase(record.action?.kind)}</Value>
            <Value label="Case">
              {record.case && <CaseLink id={record.case.id} />}
            </Value>
            <Value label="Case revision">{record.case?.revision}</Value>
            <Value label="Submitted">
              <StaffTime value={record.created_at} />
            </Value>
            {record.action?.expires_at && (
              <Value label="Action expiry">
                <StaffTime value={record.action.expires_at} />
              </Value>
            )}
            {record.action?.ended_at && (
              <Value label="Action ended">
                <StaffTime value={record.action.ended_at} />
              </Value>
            )}
          </Values>
          {record.reason && (
            <div className="staff-prose">
              <h3>Appellant statement</h3>
              <p>{record.reason}</p>
            </div>
          )}
        </section>
        <section aria-label="Appeal decisions">
          <h2>Independent review</h2>
          <p>
            Only an independent authorized reviewer can decide this appeal.
            Enforcement remains in effect according to the action record.
          </p>
          {!reviewable && <p>The recorded outcome is final.</p>}
          {reviewable && !canDecide && (
            <p>
              Your staff access permits reading this appeal. The applicable
              enforcement and copyright permissions are required for decisions.
            </p>
          )}
          {reviewable && canDecide && record.case && (
            <Action
              tone="outline"
              disabled={updating}
              onClick={() => setOpen(true)}
            >
              Record appeal decision
            </Action>
          )}
          <ActionNotice notice={notice} />
        </section>
      </div>
      {open && (
        <DecisionDialog
          heading="Appeal decision"
          operation="staff_appeals_decide_create"
          record={record}
          revision={record.case.revision}
          outcomes={appealOutcomes}
          appeal
          dismiss={() => setOpen(false)}
          feedback={feedback}
          policy="A decision applies to the single referenced enforcement action."
        />
      )}
    </>
  );
}

function DecisionDialog({
  heading,
  operation,
  record,
  revision,
  outcomes,
  dismiss,
  feedback,
  policy,
  appeal,
}) {
  const [state, setState] = useState('');
  return (
    <ActionDialog
      heading={heading}
      operation={operation}
      id={record.id}
      revision={revision}
      dismiss={dismiss}
      feedback={feedback}
      validation={
        appeal
          ? 'Check that the appeal can still be decided and that any modified expiry is shorter and in the future.'
          : 'Check the current complaint stage and the review note.'
      }
      build={(fields) => {
        const note = readText(fields, 'note');
        if (!outcomes.includes(state) || !note)
          throw new Error('Choose a decision and provide a note.');
        const expiry =
          state === 'modified'
            ? dateInput(readText(fields, 'expires_at'))
            : undefined;
        if (
          state === 'modified' &&
          (!expiry ||
            (record.action.expires_at &&
              Date.parse(expiry) >= Date.parse(record.action.expires_at)))
        )
          throw new Error(
            'Choose a future expiry earlier than the existing expiry.',
          );
        return { revision, state, note, ...(expiry && { expires_at: expiry }) };
      }}
      summarize={(payload) => (
        <ActionSummary>
          <Values>
            <Value
              label={appeal ? 'Appeal identifier' : 'Complaint identifier'}
            >
              {record.id}
            </Value>
            {appeal && (
              <Value label="Action identifier">
                {record.account_action || record.content_action}
              </Value>
            )}
            <Value label="Case revision">{payload.revision}</Value>
            <Value label="Decision">{decisionLabel(payload.state)}</Value>
            <Value label="Internal note">{payload.note}</Value>
            {payload.expires_at && (
              <Value label="New expiry">
                <StaffTime value={payload.expires_at} />
              </Value>
            )}
          </Values>
          <p>{appeal ? appealImpacts[payload.state] : policy}</p>
        </ActionSummary>
      )}
    >
      <p>{policy}</p>
      <Select
        label="Decision"
        value={state}
        required
        onChange={(event) => setState(event.target.value)}
      >
        <option value="">Choose a decision</option>
        {outcomes.map((choice) => (
          <option key={choice} value={choice}>
            {decisionLabel(choice)}
          </option>
        ))}
      </Select>
      {state === 'modified' && (
        <Field
          label="New expiry (local time)"
          name="expires_at"
          type="datetime-local"
          required
        />
      )}
      <Note label="Internal note" required />
    </ActionDialog>
  );
}

function decisionLabel(state) {
  return (
    {
      upheld: 'Uphold',
      reversed: 'Reverse',
      referred: 'Refer',
      modified: 'Modify expiry',
      review: 'Move to review',
      information: 'Request information',
      accepted: 'Accept',
      rejected: 'Reject',
      resolved: 'Resolve',
    }[state] || titleCase(state)
  );
}
