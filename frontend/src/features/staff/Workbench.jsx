import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { Action } from '../../components/Action';
import { Placeholder } from '../../components/Notice';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { CollectionState } from '../discovery/Collection';
import { useSafetyWrite } from '../safety/data';
import { dateLabel } from '../track/data';
import {
  staffFailure,
  titleCase,
  useStaff,
  useStaffCollection,
  useStaffRecord,
  uuid,
} from './data';

export const short = (id) => id?.slice(0, 8);
export const target = (record) => {
  const kind = ['track', 'playlist', 'account', 'comment', 'repost'].find(
    (key) => record[key],
  );
  return kind ? { kind, id: record[kind] } : null;
};

export function StaffTime({ value }) {
  return value ? (
    <time dateTime={value}>{dateLabel(value)}</time>
  ) : (
    'Not recorded'
  );
}

export function Values({ children }) {
  return <dl className="staff-values">{children}</dl>;
}

export function Value({ label, children }) {
  if (children == null || children === '') return null;
  return (
    <div>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

export function Evidence({ values, title = true }) {
  if (!Array.isArray(values) || !values.length) return null;
  return (
    <div className="staff-evidence">
      {title && <span>Evidence references</span>}
      <ul>
        {values.map((value, index) => (
          <li key={index}>{value}</li>
        ))}
      </ul>
    </div>
  );
}

export function WorkHeader({ title, description, back, backLabel }) {
  return (
    <header className="staff-heading">
      {back && <Link to={back}>{backLabel}</Link>}
      <h1>{title}</h1>
      {description && <p>{description}</p>}
    </header>
  );
}

export function Queue({
  title,
  description,
  label,
  operation,
  sort,
  children,
}) {
  const [ordering, setOrdering] = useState('');
  const result = useStaffCollection(operation, { ordering });
  return (
    <>
      <WorkHeader title={title} description={description} />
      <div className="staff-queue-tools">
        {result.data && (
          <p>
            {result.data.pages[0].count} {label.toLowerCase()}
          </p>
        )}
        {sort && (
          <Select
            label="Order by"
            value={ordering}
            onChange={(event) => setOrdering(event.target.value)}
          >
            <option value="">Queue order</option>
            <option value="-created_at">Newest first</option>
            <option value="created_at">Oldest first</option>
          </Select>
        )}
      </div>
      <CollectionState
        result={result}
        label={label}
        emptyMessage="The server returned an empty queue."
      >
        <ul className="staff-rows">
          {result.items.map((record) => (
            <li key={record.id}>{children(record)}</li>
          ))}
        </ul>
      </CollectionState>
    </>
  );
}

export function RecordPage({ title, queue, queueLabel, operation, children }) {
  const { id } = useParams();
  return (
    <>
      <WorkHeader title={title} back={queue} backLabel={queueLabel} />
      {uuid.test(id || '') ? (
        <RemoteRecord key={id} operation={operation} id={id}>
          {children}
        </RemoteRecord>
      ) : (
        <p role="alert">This record is unavailable.</p>
      )}
    </>
  );
}

function RemoteRecord({ operation, id, children }) {
  const result = useStaffRecord(operation, id);
  if (result.isPending) return <Placeholder label="Loading record" />;
  if (result.isError) {
    if ([403, 404].includes(result.error.status))
      return <p role="alert">{staffFailure(result.error)}</p>;
    return <CollectionState result={{ ...result, items: [] }} label="record" />;
  }
  return children(result.data, result.isFetching);
}

export function Select({ label, children, ...props }) {
  return (
    <label>
      {label}
      <select {...props}>{children}</select>
    </label>
  );
}

export function Note({
  label = 'Note',
  name = 'note',
  maxLength = 10000,
  required,
}) {
  return (
    <label>
      {label}
      <textarea
        name={name}
        maxLength={maxLength}
        required={required}
        rows={4}
      />
    </label>
  );
}

export const readText = (fields, key) => String(fields.get(key) ?? '').trim();

export function dateInput(value) {
  if (!value) return undefined;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) throw new Error('Enter a valid expiry.');
  if (date.getTime() <= Date.now()) throw new Error('Choose a future expiry.');
  return date.toISOString();
}

export function ActionDialog({
  heading,
  operation,
  id,
  revision,
  dismiss,
  feedback,
  build,
  summarize,
  validation,
  danger,
  children,
}) {
  const { request } = useStaff();
  const cache = useQueryClient();
  const write = useSafetyWrite();
  const [draft, setDraft] = useState(null);
  const [fieldError, setFieldError] = useState('');
  function prepare(event) {
    event.preventDefault();
    setFieldError('');
    try {
      setDraft(build(new FormData(event.currentTarget)));
    } catch (error) {
      setFieldError(error.message);
    }
  }
  async function confirm() {
    const outcome = await write.run(async (signal) => {
      try {
        const response = await request(operation, {
          parameters: { id },
          payload: draft,
          signal,
        });
        return { response };
      } catch (error) {
        if (error.status === 409) return { conflict: true };
        throw error;
      }
    });
    if (!outcome) return;
    if (outcome.conflict) {
      dismiss();
      feedback(staffFailure({ status: 409 }), true);
      void cache.invalidateQueries();
    } else if (outcome.response) {
      dismiss();
      feedback('The server confirmed the action.');
      void cache.invalidateQueries();
    }
  }
  return (
    <SurfaceDialog
      visible
      heading={heading}
      dismiss={() => !write.busy && dismiss()}
    >
      <form
        className="staff-form"
        hidden={!!draft}
        onSubmit={(event) => {
          if (revision == null) return event.preventDefault();
          prepare(event);
        }}
      >
        {children}
        {fieldError && <p role="alert">{fieldError}</p>}
        <Action type="submit" disabled={revision == null}>
          Review action
        </Action>
      </form>
      {draft && (
        <div className="staff-form">
          {summarize(draft)}
          {write.error && (
            <p role="alert">{staffFailure(write.error, validation)}</p>
          )}
          {draft.revision !== revision && (
            <p role="alert">
              The record changed. Return to edit and review the current
              revision.
            </p>
          )}
          <div className="row staff-action-row">
            <Action
              tone="outline"
              autoFocus
              disabled={write.busy}
              onClick={() => setDraft(null)}
            >
              Back to edit
            </Action>
            <Action
              tone={danger ? 'danger' : 'accent'}
              disabled={
                write.busy || write.wait > 0 || draft.revision !== revision
              }
              onClick={confirm}
            >
              {write.busy
                ? 'Submitting…'
                : write.wait
                  ? `Try again in ${write.wait}s`
                  : 'Confirm action'}
            </Action>
          </div>
        </div>
      )}
    </SurfaceDialog>
  );
}

export function useActionNotice() {
  const [notice, setNotice] = useState(null);
  return [notice, (message, failed = false) => setNotice({ message, failed })];
}

export function ActionNotice({ notice }) {
  return (
    notice && (
      <p className="staff-notice" role={notice.failed ? 'alert' : 'status'}>
        {notice.message}
      </p>
    )
  );
}

export function ActionSummary({ children }) {
  return (
    <section className="staff-confirmation" aria-label="Action summary">
      <h3>Review before confirming</h3>
      {children}
    </section>
  );
}

export function CaseLink({ id }) {
  const { capabilities } = useStaff();
  return capabilities.has('review_cases') ? (
    <Link to={`/staff/cases/${id}`}>{id}</Link>
  ) : (
    id
  );
}

export function QueueTitle({ path, id, label }) {
  return (
    <Link to={`${path || '.'}/${id}`} aria-label={`${label} ${id}`}>
      {label} {short(id)}
    </Link>
  );
}

export function StateLabel({ state }) {
  return <span className="staff-status">{titleCase(state)}</span>;
}
