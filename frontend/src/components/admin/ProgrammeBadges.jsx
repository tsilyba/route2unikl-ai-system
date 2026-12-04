// frontend/src/components/admin/ProgrammeBadges.jsx
//
// Status and rule-state badges for the Manage Programmes pages (Admin Batch 1).
import { getRuleStateLabel, getRuleStateTone } from '../../utils/adminProgrammes';

const BADGE_TONES = {
  success: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  info: 'bg-blue-50 text-blue-700 ring-blue-200',
  warning: 'bg-amber-50 text-amber-800 ring-amber-200',
  danger: 'bg-red-50 text-red-700 ring-red-200',
  neutral: 'bg-slate-100 text-slate-700 ring-slate-200',
};

export const Badge = ({ tone = 'neutral', children, title }) => (
  <span title={title} className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold ring-1 ring-inset ${BADGE_TONES[tone] ?? BADGE_TONES.neutral}`}>
    {children}
  </span>
);

export const StatusBadge = ({ status }) =>
  status === 'active' ? <Badge tone="success">Active</Badge> : <Badge tone="neutral">Archived</Badge>;

// `missing`: no rules object is stored (display label only; the state itself is unchanged).
export const RuleStateBadge = ({ state, missing = false }) => (
  <Badge tone={missing ? 'neutral' : getRuleStateTone(state)}>{getRuleStateLabel(state, missing)}</Badge>
);
