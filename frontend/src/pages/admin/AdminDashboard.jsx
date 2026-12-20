// frontend/src/pages/admin/AdminDashboard.jsx
//
// Admin Dashboard. Rendered inside AdminLayout, which only shows admin content after the Firebase claim check and the
// server check (GET /api/admin/verify) have both succeeded.
//
// Statistics (Admin Batch 2) come from GET /api/admin/dashboard and are counted from the database at request time:
// programmes, rule states, resources and drafts; aggregate student-profile counts (no names, emails or uids);
// announcements; and the latest programme changes. A section the server could not read is shown as unavailable,
// never filled with estimated numbers.
import { useEffect, useState } from 'react';
import { Link, useOutletContext } from 'react-router-dom';
import AdminIcon from '../../components/admin/AdminIcons';
import { ADMIN_AUDIT_PATH, ADMIN_NAV_ITEMS } from '../../components/admin/adminNavigation';
import { fetchAdminDashboard } from '../../utils/adminProgrammesApi';
import { formatDateTime, getOperationLabel, getRuleStateLabel } from '../../utils/adminProgrammes';
import {
  assessmentStatistics, PREPARATION_PLAN_OPENED_LABEL, preparationPlanOpened, resultsConfirmation,
} from '../../utils/adminStatistics';

const formatVerifiedAt = (date) =>
  date instanceof Date ? date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'medium' }) : null;

const STEP_LABELS = { 1: 'Registered', 2: 'Interests chosen', 3: 'Assessment completed', 4: 'Recommendations viewed',
  5: 'Preparation plan opened', not_recorded: 'Not recorded' };

// A count from the database; a missing value is shown as "Not available", never as 0.
const Tile = ({ label, value }) => (
  <div className="min-w-0 rounded-xl bg-slate-50 px-3 py-2">
    <dt className="text-xs font-medium leading-snug text-slate-600">{label}</dt>
    <dd className={typeof value === 'number' ? 'text-xl font-bold text-slate-900' : 'text-sm font-medium text-slate-500'}>
      {typeof value === 'number' ? value : 'Not available'}
    </dd>
  </div>
);

const TILE_GRID = 'grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4';

const Panel = ({ id, title, children, link }) => (
  <section aria-labelledby={id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
      <h2 id={id} className="scroll-mt-20 text-base font-bold text-slate-900 sm:text-lg">{title}</h2>
      {link}
    </div>
    {children}
  </section>
);

const Unavailable = () => (
  <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
    This information could not be loaded right now, so no numbers are shown (this is not the same as zero).
  </p>
);

const Statistics = () => {
  const [state, setState] = useState({ loading: true, data: null });
  useEffect(() => {
    let active = true;
    fetchAdminDashboard()
      .then((data) => { if (active) setState({ loading: false, data }); })
      .catch(() => { if (active) setState({ loading: false, data: null }); });
    return () => { active = false; };
  }, []);

  if (state.loading) return <p className="text-sm text-slate-600">Loading statistics…</p>;
  if (!state.data) return <Panel id="admin-stats-title" title="Statistics"><Unavailable /></Panel>;
  const { programmes, students, announcements, recent_changes: recent } = state.data;

  return (
    <div className="grid gap-5 xl:grid-cols-2">
      <Panel id="admin-programmes-stats" title="Programme catalogue" link={<Link to="/admin/programmes" className="text-sm font-semibold text-blue-700 hover:underline">Manage</Link>}>
        {!programmes ? <Unavailable /> : (
          <dl className={TILE_GRID}>
            <Tile label="Active" value={programmes.active} />
            <Tile label="Archived" value={programmes.archived} />
            <Tile label="Invalid documents" value={programmes.invalid} />
            <Tile label="Drafts" value={programmes.draft_count} />
            <Tile label={getRuleStateLabel('RULES_PROVISIONAL')} value={programmes.rule_states.RULES_PROVISIONAL} />
            <Tile label={getRuleStateLabel('RULES_INCOMPLETE')} value={programmes.rule_states.RULES_INCOMPLETE} />
            <Tile label="Resources" value={programmes.resources} />
            <Tile label="Active without resources" value={programmes.active_without_resources} />
          </dl>
        )}
      </Panel>
      <Panel id="admin-students-stats" title="Student profiles (aggregate)" link={<Link to="/admin/users" className="text-sm font-semibold text-blue-700 hover:underline">Manage users</Link>}>
        {!students ? <Unavailable /> : (
          <div className="space-y-3">
            <dl className={TILE_GRID}>
              <Tile label="Profiles" value={students.profiles} />
              <Tile label="SPM leavers" value={students.by_student_type.spm_leaver} />
              <Tile label="Form 4/5" value={students.by_student_type.form_4_5} />
              <Tile label="Results records (self-reported)" value={students.results_records.manual_entry + students.results_records.verified + students.results_records.other} />
              {resultsConfirmation(students).map((tile) => <Tile key={tile.key} label={tile.label} value={tile.value} />)}
              {assessmentStatistics(students).map((tile) => <Tile key={tile.key} label={tile.label} value={tile.value} />)}
              <Tile label="Results uploaded" value={students.progress.hasUploadedResults} />
              <Tile label="Viewed recommendations" value={students.progress.hasViewedRecommendations} />
              <Tile label={PREPARATION_PLAN_OPENED_LABEL} value={preparationPlanOpened(students)} />
            </dl>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Journey step</p>
              <ul className="mt-1 grid gap-1 text-sm text-slate-700 sm:grid-cols-2">
                {Object.entries(students.by_journey_step).map(([step, n]) => <li key={step}>{STEP_LABELS[step] ?? step}: <strong>{n}</strong></li>)}
              </ul>
            </div>
            <p className="text-xs text-slate-500">Counts of profile documents only; grades and answers are self-reported and never shown here.</p>
          </div>
        )}
      </Panel>
      <Panel id="admin-announcements-stats" title="Announcements" link={<Link to="/admin/system" className="text-sm font-semibold text-blue-700 hover:underline">Manage</Link>}>
        {!announcements ? <Unavailable /> : (
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3"><Tile label="Draft" value={announcements.draft} /><Tile label="Published" value={announcements.published} /><Tile label="Archived" value={announcements.archived} /></dl>
        )}
      </Panel>
      <Panel id="admin-recent-changes" title="Recent programme changes" link={<Link to={ADMIN_AUDIT_PATH} className="text-sm font-semibold text-blue-700 hover:underline">Change history</Link>}>
        {!recent ? <Unavailable /> : recent.entries.length === 0 ? <p className="text-sm text-slate-600">No changes recorded.</p> : (
          <ul className="divide-y divide-slate-100 text-sm">
            {recent.entries.map((entry) => (
              <li key={entry.operation_id} className="py-2">
                <span className="font-semibold">{getOperationLabel(entry.operation)}</span> · {entry.program_title ?? entry.program_id}
                <span className="block text-xs text-slate-500">{formatDateTime(entry.recorded_at)} · {entry.by_you ? 'by you' : 'by another administrator'}</span>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
};

const AdminDashboard = () => {
  const { verification } = useOutletContext() ?? {};
  const email = verification?.email;
  const verifiedAt = formatVerifiedAt(verification?.verifiedAt);
  const modules = ADMIN_NAV_ITEMS.filter((item) => item.available && item.key !== 'dashboard');

  return (
    <div className="space-y-6">
      {/* Compact welcome: who is signed in and that the server confirmed admin access. */}
      <section className="flex flex-col gap-2 rounded-2xl bg-blue-600 px-5 py-4 text-white shadow sm:flex-row sm:items-center sm:justify-between"
        aria-labelledby="admin-welcome-title">
        <div className="min-w-0">
          <h2 id="admin-welcome-title" className="text-lg font-bold sm:text-xl">Welcome back, Administrator</h2>
          {email && <p className="wrap-anywhere text-sm text-blue-100">Signed in as <span className="font-semibold text-white">{email}</span></p>}
        </div>
        <p className="inline-flex shrink-0 items-center gap-2 self-start rounded-full bg-white/15 px-3 py-1 text-xs font-semibold sm:self-auto">
          <AdminIcon name="shield" className="h-4 w-4" />
          Access confirmed by the server{verifiedAt ? ` · ${verifiedAt}` : ''}
        </p>
      </section>

      <Statistics />

      <section aria-labelledby="admin-modules-title">
        <h2 id="admin-modules-title" className="mb-3 text-base font-bold text-slate-900 sm:text-lg">Management modules</h2>
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
          {modules.map((item) => (
            <li key={item.key}>
              <Link to={item.path} className="flex h-full flex-col rounded-2xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-blue-300 hover:shadow-md">
                <span className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600"><AdminIcon name={item.icon} /></span>
                <span className="font-semibold text-slate-900">{item.label}</span>
                <span className="mt-1 text-sm text-slate-600">{item.description}</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
};

export default AdminDashboard;
