// frontend/src/pages/admin/AdminDashboard.jsx
//
// Admin Dashboard (Executive layout). Rendered inside AdminLayout, which only shows admin content
// after the Firebase claim check and the server check (GET /api/admin/verify) have both succeeded.
//
// Statistics come from GET /api/admin/dashboard and are counted from the database at request time:
// programmes, rule states, resources and drafts; aggregate student-profile counts (no names, emails
// or uids); announcements; and the latest programme changes. A section the server could not read is
// shown as unavailable, never filled with estimated numbers.
import { useEffect, useState } from 'react';
import { Link, useOutletContext } from 'react-router-dom';
import AdminIcon from '../../components/admin/AdminIcons';
import {
  ADMIN_AUDIT_PATH,
  ADMIN_CRITERIA_PATH,
  ADMIN_DRAFTS_PATH,
  ADMIN_PROGRAMMES_PATH,
  ADMIN_RESOURCES_PATH,
  ADMIN_SYSTEM_PATH,
  ADMIN_USERS_PATH,
} from '../../components/admin/adminNavigation';
import { fetchAdminDashboard } from '../../utils/adminProgrammesApi';
import { formatDateTime, getOperationLabel, getRuleStateLabel } from '../../utils/adminProgrammes';
import {
  assessmentStatistics,
  PREPARATION_PLAN_OPENED_LABEL,
  preparationPlanOpened,
  resultsConfirmation,
} from '../../utils/adminStatistics';

const isNum = (value) => typeof value === 'number' && Number.isFinite(value);
const formatCount = (value) => (isNum(value) ? value : 'Not available');
const toPercent = (part, total) => {
  if (!isNum(part) || !isNum(total) || total <= 0) return null;
  return Math.round((part / total) * 100);
};

const formatVerifiedAt = (date) =>
  date instanceof Date ? date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : null;

const KpiCard = ({ label, value, subtitle, to, accent = 'text-slate-900', warning = false }) => {
  const cardClasses = [
    'group flex h-full flex-col justify-between rounded-xl border bg-white p-5 shadow-xs transition',
    warning
      ? 'border-amber-300 ring-1 ring-amber-200/70 hover:border-amber-400'
      : 'border-slate-200 hover:border-slate-300',
  ].join(' ');

  return (
    <Link to={to} className={cardClasses}>
      <div className="flex items-start justify-between gap-2">
        <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-500">{label}</p>
        {warning ? (
          <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-700 ring-1 ring-inset ring-amber-200">
            Review
          </span>
        ) : (
          <span className="text-sm text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-slate-500" aria-hidden="true">
            →
          </span>
        )}
      </div>
      <div className="mt-3">
        <p className={isNum(value) ? `text-3xl font-bold tracking-tight ${accent}` : 'text-sm font-medium text-slate-500'}>
          {formatCount(value)}
        </p>
        <p className="mt-1 text-xs text-slate-500">{subtitle}</p>
      </div>
    </Link>
  );
};

const Panel = ({ id, title, subtitle, link, children }) => (
  <section aria-labelledby={id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs sm:p-6">
    <div className="mb-5 flex flex-wrap items-start justify-between gap-2">
      <div className="min-w-0">
        <h2 id={id} className="scroll-mt-20 text-base font-bold tracking-tight text-slate-900">{title}</h2>
        {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
      </div>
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

const FunnelRow = ({ step, label, value, total, barColor }) => {
  const pct = toPercent(value, total);
  const width = pct === null ? 0 : Math.min(100, Math.max(value > 0 ? 4 : 0, pct));

  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between gap-2 text-xs">
        <span className="font-medium text-slate-700">
          <span className="mr-1.5 text-slate-400">{step}.</span>
          {label}
        </span>
        <span className="shrink-0 tabular-nums">
          {isNum(value) ? (
            <>
              <strong className="font-semibold text-slate-900">{value}</strong>
              {pct !== null && <span className="ml-1 text-slate-400">({pct}%)</span>}
            </>
          ) : (
            <span className="text-slate-400">Not available</span>
          )}
        </span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
        <div
          className={`h-full rounded-full transition-all duration-300 ${barColor}`}
          style={{ width: `${width}%` }}
        />
      </div>
    </div>
  );
};

const HealthRow = ({ dotColor, title, subtitle, value, pillTone = 'neutral', to }) => {
  const pillClasses = {
    amber: 'bg-amber-50 text-amber-800 ring-amber-200',
    blue: 'bg-blue-50 text-blue-700 ring-blue-200',
    emerald: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
    neutral: 'bg-slate-100 text-slate-700 ring-slate-200',
  };

  const zeroClean = isNum(value) && value === 0 && pillTone === 'neutral';

  return (
    <div className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
      <div className="flex min-w-0 items-start gap-3">
        <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${dotColor}`} aria-hidden="true" />
        <div className="min-w-0">
          <p className="text-sm font-semibold text-slate-900">{title}</p>
          {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-3">
        {zeroClean ? (
          <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600">
            <span aria-hidden="true">✓</span> 0
          </span>
        ) : (
          <span className={`inline-flex min-w-[2rem] items-center justify-center rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums ring-1 ring-inset ${pillClasses[pillTone] ?? pillClasses.neutral}`}>
            {formatCount(value)}
          </span>
        )}
        {to && (
          <Link to={to} className="text-xs font-semibold text-blue-700 hover:text-blue-800 hover:underline">
            Review →
          </Link>
        )}
      </div>
    </div>
  );
};

const Tile = ({ label, value }) => (
  <div className="min-w-0 rounded-lg border border-slate-200 bg-white px-3 py-2">
    <dt className="text-[11px] font-medium leading-snug text-slate-500">{label}</dt>
    <dd className={isNum(value) ? 'mt-0.5 text-base font-bold tabular-nums text-slate-900' : 'mt-0.5 text-xs font-medium text-slate-400'}>
      {formatCount(value)}
    </dd>
  </div>
);

const SubStatCard = ({ label, value, accent = 'text-slate-900', warning = false, action }) => (
  <div
    className={`rounded-lg border p-3 ${
      warning ? 'border-amber-300 bg-amber-50/40' : 'border-slate-200 bg-slate-50/70'
    }`}
  >
    <p className="text-[11px] font-medium text-slate-500">{label}</p>
    <div className="mt-1.5 flex items-baseline justify-between gap-2">
      <p className={isNum(value) ? `text-xl font-bold tabular-nums ${accent}` : 'text-xs font-medium text-slate-400'}>
        {formatCount(value)}
      </p>
      {action}
    </div>
  </div>
);

const Statistics = () => {
  const [state, setState] = useState({ loading: true, data: null });
  useEffect(() => {
    let active = true;
    fetchAdminDashboard()
      .then((data) => {
        if (active) setState({ loading: false, data });
      })
      .catch(() => {
        if (active) setState({ loading: false, data: null });
      });
    return () => {
      active = false;
    };
  }, []);

  if (state.loading) {
    return (
      <div role="status" aria-live="polite" className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600 shadow-xs">
        <span className="h-4 w-4 animate-spin rounded-full border-2 border-blue-600 border-t-transparent" aria-hidden="true" />
        Loading dashboard statistics…
      </div>
    );
  }
  if (!state.data) return <Panel id="admin-stats-title" title="Statistics"><Unavailable /></Panel>;

  const { programmes, students, announcements, recent_changes: recent } = state.data;

  // Derived student metrics (kept strictly null-safe — never turning missing values into 0)
  const totalProfiles = students?.profiles;
  const spmCount = students?.by_student_type?.spm_leaver;
  const form45Count = students?.by_student_type?.form_4_5;
  const studentTypeTotal = isNum(spmCount) && isNum(form45Count) ? spmCount + form45Count : totalProfiles;
  const spmPct = toPercent(spmCount, studentTypeTotal) ?? 0;
  const form45Pct = toPercent(form45Count, studentTypeTotal) ?? 0;

  const assessmentTiles = students ? assessmentStatistics(students) : [];
  const completedAssessments = assessmentTiles.find((t) => t.key === 'completed_genuine')?.value ?? null;
  const resultsTiles = students ? resultsConfirmation(students) : [];
  const confirmedProfiles = resultsTiles.find((t) => t.key === 'confirmed_profile')?.value ?? null;
  const pendingReconfirm = resultsTiles.find((t) => t.key === 'legacy_unconfirmed')?.value ?? null;
  const selfReportedRecords = students?.results_records
    ? students.results_records.manual_entry + students.results_records.verified + students.results_records.other
    : null;
  const openedPrepCount = students ? preparationPlanOpened(students) : null;
  const openedPrepPct = toPercent(openedPrepCount, totalProfiles);

  // Programme rule readiness (accurate subset of active programmes — no double-counting)
  const activeProgs = programmes?.active;
  const provisionalCount = programmes?.rule_states?.RULES_PROVISIONAL;
  const incompleteCount = programmes?.rule_states?.RULES_INCOMPLETE;
  const readyCount =
    isNum(activeProgs) && isNum(provisionalCount) && isNum(incompleteCount)
      ? Math.max(0, activeProgs - provisionalCount - incompleteCount)
      : null;

  const actionRequiredTotal =
    isNum(incompleteCount) && isNum(pendingReconfirm)
      ? incompleteCount + pendingReconfirm
      : isNum(incompleteCount)
        ? incompleteCount
        : isNum(pendingReconfirm)
          ? pendingReconfirm
          : null;

  const actionSubtitleParts = [];
  if (isNum(incompleteCount)) actionSubtitleParts.push(`${incompleteCount} incomplete prog${incompleteCount === 1 ? '' : 's'}`);
  if (isNum(pendingReconfirm)) actionSubtitleParts.push(`${pendingReconfirm} pending reconfirm`);

  return (
    <div className="space-y-5">
      {/* Row 1: Action-first KPI strip */}
      <section aria-label="Key metrics" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Active programmes"
          value={activeProgs}
          subtitle={isNum(programmes?.resources) ? `${programmes.resources} resources linked` : 'Programme catalogue'}
          to={ADMIN_PROGRAMMES_PATH}
        />
        <KpiCard
          label="Student profiles"
          value={totalProfiles}
          subtitle={
            isNum(spmCount) && isNum(form45Count)
              ? `${spmCount} SPM · ${form45Count} Form 4/5`
              : 'Registered student profiles'
          }
          accent="text-blue-700"
          to={ADMIN_USERS_PATH}
        />
        <KpiCard
          label="Action required"
          value={actionRequiredTotal}
          subtitle={actionSubtitleParts.length > 0 ? actionSubtitleParts.join(' · ') : 'Items needing review'}
          accent={isNum(actionRequiredTotal) && actionRequiredTotal > 0 ? 'text-amber-600' : 'text-slate-900'}
          warning={isNum(actionRequiredTotal) && actionRequiredTotal > 0}
          to={isNum(incompleteCount) && incompleteCount > 0 ? ADMIN_CRITERIA_PATH : ADMIN_USERS_PATH}
        />
        <KpiCard
          label={PREPARATION_PLAN_OPENED_LABEL}
          value={openedPrepCount}
          subtitle={openedPrepPct !== null ? `${openedPrepPct}% reached Step 5` : 'Reached Step 5'}
          accent="text-emerald-600"
          to={ADMIN_USERS_PATH}
        />
      </section>

      {/* Row 2: 50/50 split — Student Journey & Programme Catalogue Health */}
      <div className="grid gap-5 xl:grid-cols-2">
        <Panel
          id="admin-students-stats"
          title="Student Journey & Overview"
          subtitle="5-step progress across registered student profiles"
          link={
            <Link to={ADMIN_USERS_PATH} className="text-xs font-semibold text-blue-700 hover:underline">
              Manage users →
            </Link>
          }
        >
          {!students ? (
            <Unavailable />
          ) : (
            <div className="space-y-5">
              <div className="space-y-3.5">
                <FunnelRow step="1" label="Profiles Created" value={totalProfiles} total={totalProfiles} barColor="bg-slate-800" />
                <FunnelRow
                  step="2"
                  label="Results Uploaded"
                  value={students.progress?.hasUploadedResults}
                  total={totalProfiles}
                  barColor="bg-blue-600"
                />
                <FunnelRow
                  step="3"
                  label="Assessments Completed"
                  value={completedAssessments}
                  total={totalProfiles}
                  barColor="bg-indigo-500"
                />
                <FunnelRow
                  step="4"
                  label="Viewed Recommendations"
                  value={students.progress?.hasViewedRecommendations}
                  total={totalProfiles}
                  barColor="bg-sky-500"
                />
                <FunnelRow
                  step="5"
                  label={PREPARATION_PLAN_OPENED_LABEL}
                  value={openedPrepCount}
                  total={totalProfiles}
                  barColor="bg-emerald-500"
                />
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
                <div className="mb-2 flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-700">Student Type Split</span>
                  <span className="font-medium text-slate-500">
                    {isNum(studentTypeTotal) ? `${studentTypeTotal} Total` : 'Not available'}
                  </span>
                </div>
                <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
                  <div className="bg-slate-800 transition-all" style={{ width: `${spmPct}%` }} />
                  <div className="bg-amber-400 transition-all" style={{ width: `${form45Pct}%` }} />
                </div>
                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-xs bg-slate-800" aria-hidden="true" />
                    SPM Leavers: <strong className="text-slate-900">{formatCount(spmCount)}</strong>
                    {isNum(spmCount) && isNum(studentTypeTotal) && studentTypeTotal > 0 && (
                      <span className="text-slate-400">({spmPct}%)</span>
                    )}
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-xs bg-amber-400" aria-hidden="true" />
                    Form 4/5 Students: <strong className="text-slate-900">{formatCount(form45Count)}</strong>
                    {isNum(form45Count) && isNum(studentTypeTotal) && studentTypeTotal > 0 && (
                      <span className="text-slate-400">({form45Pct}%)</span>
                    )}
                  </span>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <SubStatCard label="Self-Reported" value={selfReportedRecords} />
                <SubStatCard label="Confirmed" value={confirmedProfiles} accent="text-emerald-600" />
                <SubStatCard
                  label="Pending Reconfirm"
                  value={pendingReconfirm}
                  accent={isNum(pendingReconfirm) && pendingReconfirm > 0 ? 'text-amber-600' : 'text-slate-900'}
                  warning={isNum(pendingReconfirm) && pendingReconfirm > 0}
                  action={
                    isNum(pendingReconfirm) && pendingReconfirm > 0 ? (
                      <Link to={ADMIN_USERS_PATH} className="text-[11px] font-semibold text-amber-700 underline hover:text-amber-800">
                        Review
                      </Link>
                    ) : null
                  }
                />
              </div>

              <details className="rounded-lg border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-xs text-slate-600">
                <summary className="cursor-pointer select-none font-semibold text-slate-700">
                  Detailed assessment &amp; confirmation breakdown
                </summary>
                <dl className="mt-3 grid gap-2.5 sm:grid-cols-2">
                  {resultsConfirmation(students).map((tile) => <Tile key={tile.key} label={tile.label} value={tile.value} />)}
                  {assessmentStatistics(students).map((tile) => <Tile key={tile.key} label={tile.label} value={tile.value} />)}
                  <Tile label={PREPARATION_PLAN_OPENED_LABEL} value={preparationPlanOpened(students)} />
                </dl>
              </details>

              <p className="text-[11px] text-slate-400">
                Counts of profile documents only; grades and answers are self-reported and never shown here.
              </p>
            </div>
          )}
        </Panel>

        <Panel
          id="admin-programmes-stats"
          title="Programme Catalogue"
          subtitle="Rule readiness, resource coverage & publishing status"
          link={
            <Link to={ADMIN_PROGRAMMES_PATH} className="text-xs font-semibold text-blue-700 hover:underline">
              Manage →
            </Link>
          }
        >
          {!programmes ? (
            <Unavailable />
          ) : (
            <div className="space-y-5">
              {/* Accurate stacked bar of active programmes only (no double-counting) */}
              <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
                <div className="mb-2 flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-700">Active Rule Readiness</span>
                  <span className="font-medium text-slate-500">
                    {isNum(activeProgs) ? `${activeProgs} Active Programmes` : 'Not available'}
                  </span>
                </div>
                <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
                  {isNum(readyCount) && readyCount > 0 && (
                    <div className="bg-emerald-500" style={{ width: `${toPercent(readyCount, activeProgs) ?? 0}%` }} />
                  )}
                  {isNum(provisionalCount) && provisionalCount > 0 && (
                    <div className="bg-blue-600" style={{ width: `${toPercent(provisionalCount, activeProgs) ?? 0}%` }} />
                  )}
                  {isNum(incompleteCount) && incompleteCount > 0 && (
                    <div className="bg-amber-400" style={{ width: `${toPercent(incompleteCount, activeProgs) ?? 0}%` }} />
                  )}
                </div>
                <div className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-slate-600">
                  {isNum(readyCount) && readyCount > 0 && (
                    <span className="inline-flex items-center gap-1.5">
                      <span className="h-2.5 w-2.5 rounded-xs bg-emerald-500" aria-hidden="true" />
                      Ready ({readyCount})
                    </span>
                  )}
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-xs bg-blue-600" aria-hidden="true" />
                    {getRuleStateLabel('RULES_PROVISIONAL')} ({formatCount(provisionalCount)})
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-xs bg-amber-400" aria-hidden="true" />
                    {getRuleStateLabel('RULES_INCOMPLETE')} ({formatCount(incompleteCount)})
                  </span>
                </div>
              </div>

              <div className="divide-y divide-slate-100">
                <HealthRow
                  dotColor="bg-amber-400"
                  title="Incomplete Programmes"
                  subtitle="Missing required criteria or metadata"
                  value={incompleteCount}
                  pillTone={isNum(incompleteCount) && incompleteCount > 0 ? 'amber' : 'neutral'}
                  to={ADMIN_CRITERIA_PATH}
                />
                <HealthRow
                  dotColor="bg-blue-600"
                  title="Provisional Programmes"
                  subtitle="Awaiting final verification sign-off"
                  value={provisionalCount}
                  pillTone={isNum(provisionalCount) && provisionalCount > 0 ? 'blue' : 'neutral'}
                  to={ADMIN_PROGRAMMES_PATH}
                />
                <HealthRow
                  dotColor="bg-emerald-500"
                  title="Preparatory Resources"
                  subtitle={
                    isNum(programmes.active_without_resources)
                      ? `${programmes.active_without_resources} active programme${programmes.active_without_resources === 1 ? '' : 's'} without resources`
                      : undefined
                  }
                  value={programmes.resources}
                  pillTone="emerald"
                  to={ADMIN_RESOURCES_PATH}
                />
                <HealthRow
                  dotColor="bg-slate-300"
                  title="Drafts"
                  value={programmes.draft_count}
                  to={programmes.draft_count > 0 ? ADMIN_DRAFTS_PATH : undefined}
                />
                <HealthRow
                  dotColor="bg-slate-300"
                  title="Invalid Documents"
                  value={programmes.invalid}
                  pillTone={isNum(programmes.invalid) && programmes.invalid > 0 ? 'amber' : 'neutral'}
                  to={programmes.invalid > 0 ? ADMIN_PROGRAMMES_PATH : undefined}
                />
                <HealthRow
                  dotColor="bg-slate-400"
                  title="Archived Programmes"
                  value={programmes.archived}
                  to={programmes.archived > 0 ? ADMIN_PROGRAMMES_PATH : undefined}
                />
              </div>
            </div>
          )}
        </Panel>
      </div>

      {/* Row 3: 50/50 split — Announcements & Recent programme changes */}
      <div className="grid gap-5 xl:grid-cols-2">
        <Panel
          id="admin-announcements-stats"
          title="Announcements"
          subtitle="Visibility status for students"
          link={
            <Link to={ADMIN_SYSTEM_PATH} className="text-xs font-semibold text-blue-700 hover:underline">
              Manage →
            </Link>
          }
        >
          {!announcements ? (
            <Unavailable />
          ) : (
            <div className="grid grid-cols-3 gap-3">
              <SubStatCard label="Published" value={announcements.published} accent="text-emerald-600" />
              <SubStatCard label="Draft" value={announcements.draft} />
              <SubStatCard label="Archived" value={announcements.archived} />
            </div>
          )}
        </Panel>

        <Panel
          id="admin-recent-changes"
          title="Recent Programme Changes"
          subtitle="Latest recorded catalogue updates"
          link={
            <Link to={ADMIN_AUDIT_PATH} className="text-xs font-semibold text-blue-700 hover:underline">
              Change history →
            </Link>
          }
        >
          {!recent ? (
            <Unavailable />
          ) : recent.entries.length === 0 ? (
            <p className="text-sm text-slate-500">No changes recorded.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {recent.entries.map((entry) => (
                <li key={entry.operation_id} className="py-2.5 first:pt-0 last:pb-0">
                  <p className="text-slate-800">
                    <span className="font-semibold text-slate-900">{getOperationLabel(entry.operation)}</span>
                    <span className="mx-1.5 text-slate-300">·</span>
                    <span>{entry.program_title ?? entry.program_id}</span>
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {formatDateTime(entry.recorded_at)} · {entry.by_you ? 'by you' : 'by another administrator'}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </div>
  );
};

const AdminDashboard = () => {
  const { verification } = useOutletContext() ?? {};
  const email = verification?.email;
  const verifiedAt = formatVerifiedAt(verification?.verifiedAt);

  return (
    <div className="space-y-5">
      <section
        className="flex flex-wrap items-center justify-between gap-3"
        aria-labelledby="admin-welcome-title"
      >
        <div className="min-w-0">
          <h2 id="admin-welcome-title" className="text-2xl font-bold tracking-tight text-slate-900">
            Dashboard
          </h2>
          <p className="mt-0.5 text-sm text-slate-500">
            {email ? `Signed in as ${email}` : 'Overview of student progress and programme catalogue health.'}
          </p>
        </div>
        <p className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
          <AdminIcon name="shield" className="h-3.5 w-3.5" />
          Access verified{verifiedAt ? ` · ${verifiedAt}` : ''}
        </p>
      </section>

      <Statistics />
    </div>
  );
};

export default AdminDashboard;
