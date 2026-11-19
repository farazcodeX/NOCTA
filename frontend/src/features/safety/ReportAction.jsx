import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { Action } from '../../components/Action';
import { ActionMenu } from '../../components/ActionMenu';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { Field } from '../../components/Fields';
import { session } from '../../authentication/session';
import { useViewer } from '../track/data';
import {
  normalRequest,
  reasons,
  safetyError,
  safetyKey,
  targets,
  useSafetyWrite,
  validId,
} from './data';
import '../../styles/safety.css';

export function ReportAction({ kind, id, title }) {
  const viewer = useViewer();
  if (!viewer.signedIn || !Object.hasOwn(targets, kind) || !validId(id))
    return null;
  return (
    <ReportControl
      key={viewer.scope}
      scope={viewer.scope}
      kind={kind}
      id={id}
      title={title}
    />
  );
}

function ReportControl({ scope, kind, id, title }) {
  const [open, setOpen] = useState(false);
  const label = targets[kind].toLowerCase();
  return (
    <>
      <div className="safety-report-action">
        <ActionMenu
          label="More options"
          ariaLabel={`More options for ${title || label}`}
          options={[{ label: `Report ${label}`, run: () => setOpen(true) }]}
        />
      </div>
      {open && (
        <ReportDialog
          scope={scope}
          kind={kind}
          id={id}
          title={title}
          dismiss={() => setOpen(false)}
        />
      )}
    </>
  );
}

function ReportDialog({ scope, kind, id, title, dismiss }) {
  const [reason, setReason] = useState('');
  const [details, setDetails] = useState('');
  const [done, setDone] = useState(null);
  const [invalid, setInvalid] = useState('');
  const write = useSafetyWrite();
  const cache = useQueryClient();
  const label = targets[kind].toLowerCase();
  async function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!reasons.includes(reason) || !details.trim() || !form.checkValidity()) {
      setInvalid('Choose a reason and enter the required details.');
      return;
    }
    setInvalid('');
    const fields = new FormData(form);
    const payload = {
      [kind]: id,
      reason,
      details: details.trim(),
      ...(reason === 'copyright'
        ? {
            contact_email: fields.get('contact_email').trim(),
            rights_statement: fields.get('rights_statement').trim(),
          }
        : {}),
    };
    if (reason === 'copyright' && !payload.rights_statement) {
      setInvalid('Enter a rights statement.');
      return;
    }
    const result = await write.run((signal) =>
      normalRequest('reports_create', { payload, signal }),
    );
    if (result && session.scope() === scope) {
      setDone(result);
      void cache.invalidateQueries({
        queryKey: safetyKey(scope, 'reports_list'),
      });
    }
  }
  return (
    <SurfaceDialog
      visible
      heading={`Report ${label}`}
      dismiss={() => {
        if (!write.busy) dismiss();
      }}
    >
      <p className="safety-target">
        {targets[kind]} · {title || id}
      </p>
      {done ? (
        <div className="safety-stack">
          <p role="status">
            Report received. It will go through review. Submitting a report does
            not automatically remove content.
          </p>
          <Link to={`/safety/reports/${done.id}`}>View submitted report</Link>
          <Action onClick={dismiss}>Done</Action>
        </div>
      ) : (
        <form className="safety-form" noValidate onSubmit={submit}>
          <label>
            Reason
            <select
              required
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            >
              <option value="">Choose a reason</option>
              {reasons.map((value) => (
                <option key={value} value={value}>
                  {value[0].toUpperCase() + value.slice(1)}
                </option>
              ))}
            </select>
          </label>
          <label>
            Details
            <textarea
              required
              maxLength={10000}
              rows={4}
              value={details}
              onChange={(event) => setDetails(event.target.value)}
            />
          </label>
          {reason === 'copyright' && (
            <>
              <p>
                This is a content report. Formal copyright complaints use a
                separate process.
              </p>
              <Field
                label="Contact email"
                name="contact_email"
                type="email"
                required
                maxLength={254}
              />
              <label>
                Rights statement
                <textarea
                  name="rights_statement"
                  required
                  maxLength={10000}
                  rows={3}
                />
              </label>
            </>
          )}
          {invalid && <p role="alert">{invalid}</p>}
          {write.error && (
            <p role="alert">
              {safetyError(
                write.error,
                'Check your report details. The target may no longer be available.',
              )}
            </p>
          )}
          <Action type="submit" disabled={write.busy || write.wait > 0}>
            {write.busy
              ? 'Submitting…'
              : write.wait
                ? `Try again in ${write.wait}s`
                : 'Submit report'}
          </Action>
        </form>
      )}
    </SurfaceDialog>
  );
}
