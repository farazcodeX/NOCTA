import { createContext, useContext } from 'react';
import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { session } from '../../authentication/session';
import { makeApi } from '../../services/api';
import { apiOrigin } from '../../services/origin';
import { RequestFailure } from '../../services/failure';
import { nextPage, uniqueResults } from '../discovery/data';

export const StaffContext = createContext(null);
export const useStaff = () => useContext(StaffContext);
export const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

export function staffOrigin() {
  return apiOrigin(import.meta.env.VITE_API_ORIGIN, window.location.origin);
}

export function staffTransport(credentials) {
  return makeApi({
    origin: staffOrigin(),
    credentials,
    send: (url, options) =>
      fetch(url, { ...options, cache: 'no-store', redirect: 'error' }),
  });
}

export function createStaffRequest({
  scope,
  expired,
  denied,
  credentials = session,
  transport = staffTransport(credentials),
}) {
  let blockedUntil = 0;
  return async (operation, options) => {
    const pair = credentials.read();
    if (
      !pair ||
      credentials.scope() !== scope ||
      !operation.startsWith('staff_') ||
      operation === 'staff_roles_create'
    )
      throw new Error('Staff access is unavailable.');
    if (Date.now() < blockedUntil)
      throw new RequestFailure({
        status: 429,
        waitSeconds: Math.ceil((blockedUntil - Date.now()) / 1000),
      });
    try {
      return await transport(operation, options);
    } catch (error) {
      if (error.status === 429)
        blockedUntil = Date.now() + (error.waitSeconds ?? 60) * 1000;
      if (credentials.scope() === scope) {
        if (error.status === 401) {
          if (credentials.read() === pair) credentials.forget();
          else expired();
        } else if (error.code === 'staff_mfa_required') {
          expired();
        } else if (error.status === 403 && operation !== 'staff_mfa_create') {
          // A mutation may be denied because the reviewer is not independent.
          // A denied read means private cached data can no longer be displayed.
          if (!options?.payload) denied();
        }
      }
      throw error;
    }
  };
}

export function useStaffCollection(operation, { id, ordering } = {}) {
  const { request } = useStaff();
  const parameters = id ? { id } : {};
  const query = useInfiniteQuery({
    queryKey: [operation, id, ordering],
    initialPageParam: 1,
    retry: false,
    refetchOnReconnect: false,
    queryFn: async ({ pageParam, signal }) => {
      const page = await request(operation, {
        parameters,
        query: {
          page: pageParam,
          page_size: 12,
          ...(ordering && { ordering }),
        },
        signal,
      });
      if (!Array.isArray(page?.results) || !Number.isInteger(page.count))
        throw new Error('Unexpected staff collection.');
      nextPage(page, operation, staffOrigin(), parameters);
      return page;
    },
    getNextPageParam: (page, pages, previous) => {
      const next = nextPage(page, operation, staffOrigin(), parameters);
      return next > previous ? next : undefined;
    },
  });
  return { ...query, items: uniqueResults(query.data?.pages) };
}

export function useStaffRecord(operation, id) {
  const { request } = useStaff();
  return useQuery({
    queryKey: [operation, id],
    retry: false,
    refetchOnReconnect: false,
    queryFn: ({ signal }) => request(operation, { parameters: { id }, signal }),
  });
}

export function staffFailure(error, validation) {
  switch (error?.status) {
    case 400:
      return validation || 'Review the submitted values and try again.';
    case 401:
      return 'Your sign-in expired.';
    case 403:
      return 'You do not have access to perform this operation.';
    case 404:
      return 'This record is unavailable.';
    case 409:
      return 'The record changed or this action already exists. Review the current state before submitting again.';
    case 429:
      return 'Too many requests. Wait before trying again.';
    default:
      return 'The request could not be confirmed. Try again when the service is available.';
  }
}

export const sections = [
  {
    path: 'cases',
    capability: 'review_cases',
    label: 'Cases',
    description: 'Investigate reports and manage case actions.',
  },
  {
    path: 'copyright',
    capability: 'review_copyright',
    label: 'Copyright',
    description: 'Review rights complaints and record decisions.',
  },
  {
    path: 'appeals',
    capability: 'review_appeals',
    label: 'Appeals',
    description: 'Review challenges to enforcement actions.',
  },
  {
    path: 'audit',
    capability: 'read_audit',
    label: 'Audit history',
    description: 'Inspect the recorded history of moderation.',
  },
];

export const titleCase = (value) =>
  String(value || '')
    .replace(/_/g, ' ')
    .replace(/^./, (letter) => letter.toUpperCase());

export const caseTransitions = {
  open: ['investigating', 'dismissed'],
  investigating: ['escalated', 'resolved', 'dismissed'],
  escalated: ['investigating', 'resolved', 'dismissed'],
  resolved: ['investigating'],
  dismissed: ['investigating'],
};

export const copyrightTransitions = {
  submitted: ['review', 'rejected'],
  review: ['information', 'accepted', 'rejected'],
  information: ['review', 'rejected'],
  accepted: ['resolved'],
  restricted: ['resolved'],
  rejected: ['review'],
  resolved: ['review'],
};
