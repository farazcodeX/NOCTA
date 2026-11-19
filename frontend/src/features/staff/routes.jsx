import { StaffCapability, StaffFrame, StaffOverview } from './StaffFrame';
import { Cases, CaseDetail, CaseHistory } from './Cases';
import {
  AppealsQueue,
  AppealDetail,
  CopyrightQueue,
  CopyrightDetail,
} from './Reviews';
import { AuditQueue, AuditDetail } from './Audit';

export const staffRoutes = {
  path: 'staff',
  element: <StaffFrame />,
  children: [
    { index: true, element: <StaffOverview /> },
    {
      element: <StaffCapability capability="review_cases" />,
      children: [
        { path: 'cases', element: <Cases /> },
        { path: 'cases/:id', element: <CaseDetail /> },
        { path: 'cases/:id/history', element: <CaseHistory /> },
      ],
    },
    {
      element: <StaffCapability capability="review_copyright" />,
      children: [
        { path: 'copyright', element: <CopyrightQueue /> },
        { path: 'copyright/:id', element: <CopyrightDetail /> },
      ],
    },
    {
      element: <StaffCapability capability="review_appeals" />,
      children: [
        { path: 'appeals', element: <AppealsQueue /> },
        { path: 'appeals/:id', element: <AppealDetail /> },
      ],
    },
    {
      element: <StaffCapability capability="read_audit" />,
      children: [
        { path: 'audit', element: <AuditQueue /> },
        { path: 'audit/:id', element: <AuditDetail /> },
      ],
    },
  ],
};
