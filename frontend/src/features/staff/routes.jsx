import { deferred } from '../../routes/deferred';

const loadFrame = () => import('./StaffFrame');
const loadCases = () => import('./Cases');
const loadReviews = () => import('./Reviews');
const loadAudit = () => import('./Audit');

const StaffFrame = deferred(loadFrame, 'StaffFrame');
const StaffOverview = deferred(loadFrame, 'StaffOverview');
const Cases = deferred(loadCases, 'Cases');
const CaseDetail = deferred(loadCases, 'CaseDetail');
const CaseHistory = deferred(loadCases, 'CaseHistory');
const AppealsQueue = deferred(loadReviews, 'AppealsQueue');
const AppealDetail = deferred(loadReviews, 'AppealDetail');
const CopyrightQueue = deferred(loadReviews, 'CopyrightQueue');
const CopyrightDetail = deferred(loadReviews, 'CopyrightDetail');
const AuditQueue = deferred(loadAudit, 'AuditQueue');
const AuditDetail = deferred(loadAudit, 'AuditDetail');

export const staffRoutes = {
  path: 'staff',
  lazy: StaffFrame,
  children: [
    { index: true, lazy: StaffOverview },
    {
      lazy: deferred(loadFrame, 'StaffCapability', {
        capability: 'review_cases',
      }),
      children: [
        { path: 'cases', lazy: Cases },
        { path: 'cases/:id', lazy: CaseDetail },
        { path: 'cases/:id/history', lazy: CaseHistory },
      ],
    },
    {
      lazy: deferred(loadFrame, 'StaffCapability', {
        capability: 'review_copyright',
      }),
      children: [
        { path: 'copyright', lazy: CopyrightQueue },
        { path: 'copyright/:id', lazy: CopyrightDetail },
      ],
    },
    {
      lazy: deferred(loadFrame, 'StaffCapability', {
        capability: 'review_appeals',
      }),
      children: [
        { path: 'appeals', lazy: AppealsQueue },
        { path: 'appeals/:id', lazy: AppealDetail },
      ],
    },
    {
      lazy: deferred(loadFrame, 'StaffCapability', {
        capability: 'read_audit',
      }),
      children: [
        { path: 'audit', lazy: AuditQueue },
        { path: 'audit/:id', lazy: AuditDetail },
      ],
    },
  ],
};
