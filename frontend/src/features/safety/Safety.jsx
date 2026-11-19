import { useState } from 'react';
import {
  Link,
  NavLink,
  Outlet,
  useOutletContext,
  useParams,
} from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { Action } from '../../components/Action';
import { BlankState, Placeholder } from '../../components/Notice';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { CollectionState } from '../discovery/Collection';
import { dateLabel, useViewer } from '../track/data';
import {
  normalRequest,
  safetyError,
  safetyKey,
  targets,
  useSafetyDetail,
  useSafetyList,
  useSafetyWrite,
  validId,
} from './data';
import '../../styles/safety.css';

const reportStates = {
  open: 'Open',
  investigating: 'Under review',
  resolved: 'Resolved',
  dismissed: 'Dismissed',
  withdrawn: 'Withdrawn',
};
const appealStates = {
  pending: 'Pending',
  upheld: 'Action upheld',
  reversed: 'Action reversed',
  referred: 'Referred for review',
  modified: 'Action modified',
};
const restrictionLabels = {
  warning: 'Account warning',
  suspend: 'Account suspension',
  upload: 'Upload restriction',
  publish: 'Publishing restriction',
  comment: 'Comment restriction',
  interaction: 'Interaction restriction',
  hide: 'Content hidden',
  quarantine: 'Content quarantined',
  comments: 'Comments restricted',
};
const restrictionDescriptions = {
  suspend: 'Ordinary account access is suspended.',
  upload: 'Audio upload actions are restricted.',
  publish: 'Publication actions are restricted.',
  comment: 'Commenting actions are restricted.',
  interaction: 'Social and editing actions may be restricted.',
  hide: 'Visibility of the affected content is restricted.',
  quarantine: 'Access to the affected content is restricted.',
  comments: 'Commenting on the affected content is restricted.',
};
const titleCase = (value) =>
  value ? value[0].toUpperCase() + value.slice(1) : '';
const reference = (id) => id.slice(0, 8);
const targetKind = (record) => Object.keys(targets).find((key) => record[key]);
function recordTarget(record) {
  const kind = targetKind(record);
  return kind ? `${targets[kind]} · ${record[kind]}` : 'Target unavailable';
}
function DateValue({ value }) {
  return <time dateTime={value}>{dateLabel(value)}</time>;
}
function DetailState({ result, id, children }) {
  if (!validId(id) || result.error?.status === 404)
    return (
      <BlankState heading="Record unavailable">
        This record is unavailable to your account.
      </BlankState>
    );
  if (result.isPending) return <Placeholder label="Loading record" />;
  if (result.isError)
    return <CollectionState result={{ ...result, items: [] }} label="Record" />;
  return children(result.data);
}
export function SafetyFrame() {
  const viewer = useViewer();
  return (
    <section className="safety-page" key={viewer.scope}>
      <nav className="safety-nav" aria-label="Safety Center">
        <NavLink to="/safety" end>
          Overview
        </NavLink>
        <NavLink to="/safety/reports">My reports</NavLink>
        <NavLink to="/safety/restrictions">Restrictions</NavLink>
        <NavLink to="/safety/appeals">Appeals</NavLink>
      </nav>
      <Outlet
        context={{
          scope: viewer.scope,
          request: normalRequest,
          base: '/safety',
        }}
      />
    </section>
  );
}
export function SafetyOverview() {
  const context = useOutletContext();
  const restrictions = useSafetyList(context, 'me_restrictions_list');
  const count = restrictions.data?.pages[0].count;
  return (
    <div className="safety-stack">
      <header>
        <h1>Safety Center</h1>
        <p>
          Report content, review restrictions and request a review of an action
          affecting you.
        </p>
      </header>
      {restrictions.isPending ? (
        <Placeholder label="Loading account restrictions" />
      ) : restrictions.isError ? (
        <CollectionState result={restrictions} label="Account restrictions" />
      ) : (
        <p>
          {count} account restriction {count === 1 ? 'record' : 'records'}.{' '}
          <Link to="restrictions">View restrictions</Link>
        </p>
      )}
      <section>
        <h2>Report content</h2>
        <p>
          Open the options beside a track, playlist, public profile or comment
          to submit a report.
        </p>
        <Link to="/discover">Browse music</Link>
      </section>
      <section>
        <h2>My reports</h2>
        <Link to="reports">View submitted reports</Link>
      </section>
      <section>
        <h2>Appeals</h2>
        <Link to="appeals">View your appeals</Link>
      </section>
    </div>
  );
}
export function ReportList() {
  const context = useOutletContext();
  const result = useSafetyList(context, 'reports_list');
  return (
    <>
      <header>
        <h1>My reports</h1>
        <p>Review reports you have submitted.</p>
      </header>
      <CollectionState
        result={result}
        label="Reports"
        emptyMessage="Reports you submit will appear here."
      >
        <ul className="safety-records">
          {result.items.map((report) => (
            <li key={report.id}>
              <Link to={report.id}>Report {reference(report.id)}</Link>
              <p>
                {targets[targetKind(report)] || 'Target unavailable'} ·{' '}
                {titleCase(report.reason)} ·{' '}
                {reportStates[report.status] || 'Status unavailable'}
              </p>
              <DateValue value={report.created_at} />
            </li>
          ))}
        </ul>
      </CollectionState>
    </>
  );
}
export function ReportDetail() {
  const { id } = useParams();
  const context = useOutletContext();
  const result = useSafetyDetail(context, 'reports_retrieve', id);
  return (
    <>
      <Link to="/safety/reports">Back to My reports</Link>
      <h1>Report details</h1>
      <DetailState result={result} id={id}>
        {(report) => (
          <ReportRecord key={id} context={context} report={report} />
        )}
      </DetailState>
    </>
  );
}
function ReportRecord({ context, report }) {
  const [open, setOpen] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const write = useSafetyWrite();
  const cache = useQueryClient();
  async function withdraw() {
    const result = await write.run((signal) =>
      context.request('reports_withdraw_create', {
        parameters: { id: report.id },
        signal,
      }),
    );
    if (!result) return;
    cache.setQueryData(
      [...safetyKey(context.scope, 'reports_retrieve'), report.id],
      result,
    );
    void cache.invalidateQueries({
      queryKey: safetyKey(context.scope, 'reports_list'),
    });
    setOpen(false);
    setConfirmed(true);
  }
  const eligible = report.status === 'open' && write.error?.status !== 400;
  return (
    <div className="safety-stack">
      <p className="muted">
        Report {reference(report.id)} · <DateValue value={report.created_at} />
      </p>
      <p>{recordTarget(report)}</p>
      <p>
        {titleCase(report.reason)} ·{' '}
        {reportStates[report.status] || 'Status unavailable'}
      </p>
      <p className="safety-details">{report.details}</p>
      {confirmed && <p role="status">Report withdrawn.</p>}
      {eligible ? (
        <Action tone="outline" onClick={() => setOpen(true)}>
          Withdraw report
        </Action>
      ) : (
        report.status !== 'withdrawn' && (
          <p>This report is no longer eligible for withdrawal.</p>
        )
      )}
      {report.status === 'withdrawn' && <p>Withdrawal is complete.</p>}
      {open && (
        <SurfaceDialog
          visible
          heading="Withdraw report"
          dismiss={() => {
            if (!write.busy) setOpen(false);
          }}
        >
          <p>
            Withdraw this report from your submissions? Withdrawal is available
            while the report and its review are open.
          </p>
          {write.error && (
            <p role="alert">
              {safetyError(
                write.error,
                'This report is no longer eligible for withdrawal.',
              )}
            </p>
          )}
          <div className="row">
            <Action
              tone="danger"
              disabled={!eligible || write.busy || write.wait > 0}
              onClick={withdraw}
            >
              {write.busy
                ? 'Withdrawing…'
                : write.wait
                  ? `Try again in ${write.wait}s`
                  : 'Confirm withdrawal'}
            </Action>
            <Action
              tone="outline"
              disabled={write.busy}
              onClick={() => setOpen(false)}
            >
              Keep report
            </Action>
          </div>
        </SurfaceDialog>
      )}
    </div>
  );
}
export function RestrictionLists({ context }) {
  return (
    <>
      <RestrictionList context={context} kind="account" />
      <RestrictionList context={context} kind="content" />
    </>
  );
}
export function Restrictions() {
  const context = useOutletContext();
  return (
    <>
      <h1>Restrictions</h1>
      <RestrictionLists context={context} />
    </>
  );
}
function RestrictionList({ context, kind }) {
  const account = kind === 'account';
  const label = account ? 'Account restrictions' : 'Content restrictions';
  const operation = account
    ? 'me_restrictions_list'
    : 'me_content_restrictions_list';
  const result = useSafetyList(context, operation);
  return (
    <section className="safety-section" aria-label={label}>
      <h2>{label}</h2>
      <p>
        {account
          ? 'These actions affect what your account can do.'
          : 'These actions apply to specific content you own.'}
      </p>
      <CollectionState
        result={result}
        label={label}
        emptyMessage="There are no records in this collection."
      >
        <ul className="safety-records">
          {result.items.map((item) => (
            <RestrictionRecord
              key={item.id}
              item={item}
              kind={kind}
              context={context}
            />
          ))}
        </ul>
      </CollectionState>
    </section>
  );
}
function RestrictionRecord({ item, kind, context }) {
  const [open, setOpen] = useState(false);
  const [submitted, setSubmitted] = useState(null);
  const name = restrictionLabels[item.kind] || titleCase(item.kind);
  const [observedAt] = useState(Date.now);
  const expired = item.expires_at && Date.parse(item.expires_at) <= observedAt;
  return (
    <li className="safety-stack">
      <h3>{name}</h3>
      <p className="muted">
        {item.ended_at ? 'Ended' : expired ? 'Expired' : 'Current'} · Action{' '}
        {reference(item.id)}
      </p>
      {!item.ended_at && !expired && restrictionDescriptions[item.kind] && (
        <p>{restrictionDescriptions[item.kind]}</p>
      )}
      {kind === 'content' && <p>{recordTarget(item)}</p>}
      <dl className="safety-dates">
        <dt>Started</dt>
        <dd>
          <DateValue value={item.created_at} />
        </dd>
        {item.ended_at ? (
          <>
            <dt>Ended</dt>
            <dd>
              <DateValue value={item.ended_at} />
            </dd>
          </>
        ) : (
          <>
            <dt>Expires</dt>
            <dd>
              {item.expires_at ? (
                <DateValue value={item.expires_at} />
              ) : (
                'No expiry provided'
              )}
            </dd>
          </>
        )}
      </dl>
      {submitted ? (
        <p role="status">
          Appeal submitted.{' '}
          <Link to={`${context.base}/appeals/${submitted.id}`}>
            View appeal
          </Link>
        </p>
      ) : (
        <Action tone="outline" onClick={() => setOpen(true)}>
          Request review
          <span className="visually-hidden">
            {' '}
            of {name} {reference(item.id)}
          </span>
        </Action>
      )}
      {open && (
        <AppealForm
          context={context}
          action={item}
          kind={kind}
          name={name}
          dismiss={() => setOpen(false)}
          onSaved={(value) => {
            setSubmitted(value);
            setOpen(false);
          }}
        />
      )}
    </li>
  );
}
function AppealForm({ context, action, kind, name, dismiss, onSaved }) {
  const [reason, setReason] = useState('');
  const [invalid, setInvalid] = useState(false);
  const write = useSafetyWrite();
  const cache = useQueryClient();
  async function submit(event) {
    event.preventDefault();
    if (!reason.trim() || reason.trim().length > 10000 || !validId(action.id)) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    const field = kind === 'account' ? 'account_action' : 'content_action';
    const result = await write.run((signal) =>
      context.request('appeals_create', {
        payload: { [field]: action.id, reason: reason.trim() },
        signal,
      }),
    );
    if (!result) return;
    void cache.invalidateQueries({
      queryKey: safetyKey(context.scope, 'appeals_list'),
    });
    onSaved(result);
  }
  return (
    <SurfaceDialog
      visible
      heading="Request review"
      dismiss={() => {
        if (!write.busy) dismiss();
      }}
    >
      <p>
        {name} · Action {reference(action.id)}
      </p>
      <p>
        Explain why this action should be reviewed. Submitting an appeal does
        not pause or reverse the restriction.
      </p>
      <form className="safety-form" noValidate onSubmit={submit}>
        <label>
          Appeal reason
          <textarea
            required
            maxLength={10000}
            rows={5}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </label>
        {invalid && (
          <p role="alert">Enter an appeal reason of up to 10,000 characters.</p>
        )}
        {write.error && (
          <p role="alert">
            {safetyError(
              write.error,
              'This action is not eligible for an appeal, or the reason is invalid.',
            )}
          </p>
        )}
        <Action disabled={write.busy || write.wait > 0} type="submit">
          {write.busy
            ? 'Submitting…'
            : write.wait
              ? `Try again in ${write.wait}s`
              : 'Submit appeal'}
        </Action>
      </form>
    </SurfaceDialog>
  );
}
export function AppealList() {
  const context = useOutletContext();
  const result = useSafetyList(context, 'appeals_list');
  return (
    <>
      <header>
        <h1>Appeals</h1>
        <p>
          Review the status of appeals you submitted. To request review, open a
          restriction.
        </p>
      </header>
      <Link to={`${context.base}/restrictions`}>View restrictions</Link>
      <CollectionState
        result={result}
        label="Appeals"
        emptyMessage="Appeals you submit will appear here."
      >
        <ul className="safety-records">
          {result.items.map((appeal) => (
            <li key={appeal.id}>
              <Link to={`${context.base}/appeals/${appeal.id}`}>
                Appeal {reference(appeal.id)}
              </Link>
              <p>
                {appeal.account_action ? 'Account action' : 'Content action'} ·{' '}
                {appealStates[appeal.state] || 'Status unavailable'}
              </p>
              <DateValue value={appeal.created_at} />
            </li>
          ))}
        </ul>
      </CollectionState>
    </>
  );
}
export function AppealDetail() {
  const context = useOutletContext();
  const { id } = useParams();
  const result = useSafetyDetail(context, 'appeals_retrieve', id);
  return (
    <>
      <Link to={`${context.base}/appeals`}>Back to Appeals</Link>
      <h1>Appeal details</h1>
      <DetailState result={result} id={id}>
        {(appeal) => (
          <div className="safety-stack">
            <p>
              Appeal {reference(appeal.id)} ·{' '}
              <DateValue value={appeal.created_at} />
            </p>
            <p>
              {appeal.account_action ? 'Account action' : 'Content action'} ·{' '}
              {appeal.account_action || appeal.content_action}
            </p>
            <p>{appealStates[appeal.state] || 'Status unavailable'}</p>
            <Link to={`${context.base}/restrictions`}>
              Check current restrictions
            </Link>
          </div>
        )}
      </DetailState>
    </>
  );
}
