// frontend/src/pages/admin/AdminUsers.jsx
//
// Admin "Manage Users" list (Milestone M3A) — read only.
// Data comes from GET /api/admin/users (require_admin; Firebase Admin SDK on the
// server). Search and filters live in the page URL so they survive opening a
// user's details and coming back. Disable / Enable (M3B-2) and Delete (M3B-3) are on
// the User Details page. This page also reports a completed deletion and lists
// "Incomplete deletions" (M3B-3, local emulator mode only), including accounts whose
// sign-in account is already gone and which therefore no longer appear in the list.
import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import AdminIcon from '../../components/admin/AdminIcons';
import ConfirmDialog from '../../components/admin/ConfirmDialog';
import { deleteAccount, fetchAdminUsers, fetchIncompleteDeletions, signOutToLogin } from '../../utils/adminUsersApi';
import {
  confirmationMatches,
  describeAccountAccess,
  describeActionError,
  describeActionSuccess,
  describeIncompleteDeletionsError,
  getConfirmation,
  getDeletionNotice,
} from '../../utils/adminAccountActions';
import {
  AdminUsersRequestError,
  DEFAULT_PAGE_SIZE,
  MAX_SEARCH_LENGTH,
  PROFILE_FILTERS,
  STATUS_FILTERS,
  STUDENT_TYPE_FILTERS,
  buildListSearchParams,
  buildUserListQuery,
  describeUserRequestError,
  formatDateTime,
  getPageRange,
  getSignOutControls,
  getStudentTypeLabel,
  hasActiveFilters,
  normaliseSearch,
  readListFilters,
} from '../../utils/adminUsers';

const BADGE_TONES = {
  admin: 'bg-blue-50 text-blue-700 ring-blue-200',
  student: 'bg-slate-100 text-slate-700 ring-slate-200',
  active: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  disabled: 'bg-red-50 text-red-700 ring-red-200',
  warning: 'bg-amber-50 text-amber-800 ring-amber-200',
};

const Badge = ({ tone, children }) => (
  <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${BADGE_TONES[tone]}`}>
    {children}
  </span>
);

const StatusDot = ({ disabled }) => (
  <span className={`inline-flex items-center gap-1.5 text-xs font-semibold ${disabled ? 'text-red-700' : 'text-emerald-700'}`}>
    <span className={`h-2 w-2 rounded-full ${disabled ? 'bg-red-500' : 'bg-emerald-500'}`} aria-hidden="true" />
    {disabled ? 'Disabled' : 'Active'}
  </span>
);

const getUserInitials = (user) => {
  const source = (user.name || user.email || '').trim();
  if (!source) return '?';
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  return source.slice(0, 2).toUpperCase();
};

const AccountAvatar = ({ user }) => {
  const missing = !user.is_admin && user.profile_status === 'missing';
  const tone = user.is_admin
    ? 'bg-blue-50 text-blue-700 ring-blue-200'
    : missing
      ? 'bg-amber-50 text-amber-700 ring-amber-200'
      : 'bg-slate-100 text-slate-700 ring-slate-200';
  return (
    <span
      aria-hidden="true"
      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-xs font-bold ring-1 ring-inset ${tone}`}
    >
      {getUserInitials(user)}
    </span>
  );
};

// Account type and profile badges (used in the Executive table).
const AccountTypeBadges = ({ user, profileMissing }) => (
  <span className="flex flex-wrap gap-1.5">
    {user.is_admin && <Badge tone="admin">Administrator</Badge>}
    {!user.is_admin && user.student_type && <Badge tone="student">{getStudentTypeLabel(user.student_type)}</Badge>}
    {!user.is_admin && profileMissing && <Badge tone="warning">Profile missing</Badge>}
  </span>
);

// Account type, profile and status badges. Admin status comes from the server
// (Firebase custom claim), never from the student profile.
export const AccountBadges = ({ user, profileMissing }) => (
  <span className="flex flex-wrap gap-1.5">
    {user.is_admin && <Badge tone="admin">Administrator</Badge>}
    {!user.is_admin && user.student_type && <Badge tone="student">{getStudentTypeLabel(user.student_type)}</Badge>}
    {!user.is_admin && profileMissing && <Badge tone="warning">Profile missing</Badge>}
    {user.disabled ? <Badge tone="disabled">Disabled</Badge> : <Badge tone="active">Active</Badge>}
  </span>
);

// Inline error state for the Manage Users pages. An expired session (401) signs out
// automatically; "admin access not confirmed" (403) offers a Sign out button. The
// login page opens only after Firebase sign-out succeeds; if it fails, an error and
// a retry button are shown instead.
// Reused by Manage Programmes with its own `describe` function and back-link label.
export const RequestErrorPanel = ({ error, onRetry, backTo, backLabel = 'Back to users', describe = describeUserRequestError }) => {
  const navigate = useNavigate();
  const info = describe(error);
  // 'idle' | 'pending' | 'failed'
  const [signOutStatus, setSignOutStatus] = useState(info.autoSignOut ? 'pending' : 'idle');
  const signOutControls = getSignOutControls(info, signOutStatus);

  useEffect(() => {
    if (info.autoSignOut) {
      signOutToLogin(navigate).catch(() => setSignOutStatus('failed'));
    }
  }, [info.autoSignOut, navigate]);

  const handleSignOut = () => {
    setSignOutStatus('pending');
    signOutToLogin(navigate).catch(() => setSignOutStatus('failed'));
  };

  return (
    <section role="alert" className="rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
      <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-50 text-amber-600">
        <AdminIcon name={info.kind === 'server-unreachable' ? 'server' : 'alert'} className="h-6 w-6" />
      </div>
      <h2 className="mb-2 text-lg font-bold text-slate-900">{info.title}</h2>
      <p className="mx-auto max-w-md text-sm text-slate-600">{info.message}</p>
      {signOutControls?.progress && (
        <p className="mx-auto mt-2 max-w-md text-sm font-medium text-blue-700">{signOutControls.progress}</p>
      )}
      {signOutControls?.error && (
        <p className="mx-auto mt-3 max-w-md text-sm font-medium text-red-700">{signOutControls.error}</p>
      )}
      <div className="mt-6 flex flex-col items-center justify-center gap-3 sm:flex-row">
        {info.retry && onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-bold text-white transition hover:bg-blue-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 cursor-pointer"
          >
            Try again
          </button>
        )}
        {signOutControls?.button && (
          <button
            type="button"
            onClick={handleSignOut}
            disabled={signOutControls.button.disabled}
            className="rounded-lg border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 cursor-pointer"
          >
            {signOutControls.button.label}
          </button>
        )}
        {backTo && (
          <Link
            to={backTo}
            className="rounded-lg border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600"
          >
            {backLabel}
          </Link>
        )}
      </div>
    </section>
  );
};

export const LoadingBlock = ({ label }) => (
  <div role="status" aria-live="polite" className="flex items-center justify-center gap-3 rounded-2xl border border-slate-200 bg-white p-10 text-sm font-medium text-slate-600 shadow-sm">
    <span className="h-5 w-5 animate-spin rounded-full border-2 border-blue-600 border-t-transparent" aria-hidden="true" />
    {label}
  </div>
);

const SelectFilter = ({ id, label, value, options, allLabel, onChange }) => (
  <div>
    <label htmlFor={id} className="sr-only">{label}</label>
    <select
      id={id}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm font-medium text-slate-700 transition hover:border-slate-300 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
    >
      <option value="">{allLabel}</option>
      {options.map((option) => (
        <option key={option.value} value={option.value}>{option.label}</option>
      ))}
    </select>
  </div>
);

const KpiCard = ({ label, value, subtitle, accent = 'text-slate-900', highlighted = false }) => (
  <div
    className={`rounded-xl border bg-white p-4 shadow-xs transition ${
      highlighted ? 'border-blue-600 ring-1 ring-blue-600/20' : 'border-slate-200'
    }`}
  >
    <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-500">{label}</p>
    <p className={`mt-2 text-2xl font-bold tracking-tight ${accent}`}>{value}</p>
    <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>
  </div>
);

const Pagination = ({ page, totalPages, onPage }) => (
  <nav aria-label="Pagination" className="flex items-center justify-between gap-3">
    <button
      type="button"
      onClick={() => onPage(page - 1)}
      disabled={page <= 1}
      className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-blue-600 cursor-pointer"
    >
      Previous
    </button>
    <span className="text-sm text-slate-600">Page {page} of {totalPages}</span>
    <button
      type="button"
      onClick={() => onPage(page + 1)}
      disabled={page >= totalPages}
      className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-blue-600 cursor-pointer"
    >
      Next
    </button>
  </nav>
);

const detailsLinkClasses =
  'inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-sm font-semibold text-blue-700 transition hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-blue-600';

const FEEDBACK_TONES = {
  success: 'border-emerald-200 bg-emerald-50 text-emerald-900',
  warning: 'border-amber-200 bg-amber-50 text-amber-900',
  info: 'border-blue-200 bg-blue-50 text-blue-900',
  error: 'border-red-200 bg-red-50 text-red-900',
};

const smallButtonClasses =
  'rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-blue-600 cursor-pointer';

// Unfinished deletions (M3B-3). Hidden when there are none, and on a server without account actions.
// An account whose sign-in account still exists is resumed from its User Details page (typed email
// confirmation); one whose sign-in account is already gone is finished here (typed account ID).
const IncompleteDeletionsPanel = () => {
  const [reload, setReload] = useState(0);
  const [loaded, setLoaded] = useState({ key: null, items: [], error: null });
  const [confirming, setConfirming] = useState(null); // the item whose deletion awaits confirmation
  const [pending, setPending] = useState(false);
  const [feedback, setFeedback] = useState(null);
  const submittingRef = useRef(false);

  useEffect(() => {
    let active = true;
    fetchIncompleteDeletions()
      .then((data) => {
        if (active) setLoaded({ key: reload, items: Array.isArray(data?.items) ? data.items : [], error: null });
      })
      .catch((error) => {
        if (active) setLoaded({ key: reload, items: [], error });
      });
    return () => {
      active = false;
    };
  }, [reload]);

  const finishDeletion = async () => {
    if (!confirming || submittingRef.current) return;
    submittingRef.current = true;
    setPending(true);
    setFeedback(null);
    try {
      setFeedback(describeActionSuccess(await deleteAccount(confirming.uid)));
    } catch (error) {
      setFeedback(describeActionError(error));
    } finally {
      submittingRef.current = false;
      setPending(false);
      setConfirming(null);
      setReload((n) => n + 1); // show what is still unfinished
    }
  };

  const loading = loaded.key !== reload;
  const errorText = loaded.error ? describeIncompleteDeletionsError(loaded.error) : null;
  const items = loaded.items;
  if (!feedback && !errorText && items.length === 0) return null;

  const confirmation = confirming ? getConfirmation('delete', { resume: true, uid: confirming.uid }) : null;
  const typed = confirmation?.typed;

  return (
    <section aria-labelledby="incomplete-deletions-title" className="rounded-2xl border border-amber-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="incomplete-deletions-title" className="flex items-center gap-2 text-base font-bold text-slate-900">
          <AdminIcon name="alert" className="h-5 w-5 text-amber-600" />
          Incomplete deletions
        </h2>
        <button type="button" onClick={() => setReload((n) => n + 1)} disabled={pending || loading} className={smallButtonClasses}>
          {loading ? 'Checking…' : 'Refresh'}
        </button>
      </div>
      <p className="mt-1 text-sm text-slate-600">
        Deletions that started but did not finish. They cannot be undone; resume them to finish.
      </p>
      {feedback && (
        <div role={feedback.tone === 'error' ? 'alert' : 'status'} className={`mt-3 rounded-xl border p-3 text-sm ${FEEDBACK_TONES[feedback.tone] ?? FEEDBACK_TONES.info}`}>
          <p className="font-semibold">{feedback.title}</p>
          <p className="mt-1">{feedback.message}</p>
        </div>
      )}
      {errorText && <p role="alert" className="mt-3 text-sm text-red-700">{errorText}</p>}
      {items.length > 0 && (
        <ul className="mt-3 divide-y divide-slate-100">
          {items.map((item) => {
            const view = describeAccountAccess(item);
            const canFinishHere = item.state === 'deletion_incomplete' && item.auth_status === 'missing'
              && Array.isArray(item.allowed_actions) && item.allowed_actions.includes('delete');
            const openAccount = item.state === 'deletion_incomplete' && item.auth_status !== 'missing';
            return (
              <li key={item.uid} className="space-y-2 py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-800 ring-1 ring-inset ring-amber-200">
                    {view.label}
                  </span>
                  <span className="wrap-anywhere font-mono text-xs text-slate-500">Account ID: {item.uid}</span>
                </div>
                <p className="text-sm text-slate-700">{view.description}</p>
                {view.details.length > 0 && (
                  <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
                    {view.details.map((detail) => <li key={detail}>{detail}</li>)}
                  </ul>
                )}
                {canFinishHere && (
                  <button
                    type="button"
                    onClick={() => setConfirming(item)}
                    disabled={pending || loading}
                    className="rounded-lg border border-red-300 bg-white px-3 py-1.5 text-sm font-bold text-red-700 transition hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-red-600 cursor-pointer"
                  >
                    Finish deletion
                  </button>
                )}
                {openAccount && (
                  <Link to={`/admin/users/${encodeURIComponent(item.uid)}`} className={`${detailsLinkClasses} -ml-3`}>
                    Open the account to resume the deletion
                  </Link>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {confirmation && (
        <ConfirmDialog
          title={confirmation.title}
          message={confirmation.message}
          warning={confirmation.warning}
          typedConfirmation={{ label: typed.label, value: typed.value, matches: (text) => confirmationMatches(text, typed) }}
          confirmLabel={confirmation.confirmLabel}
          pendingLabel={confirmation.pendingLabel}
          tone={confirmation.tone}
          pending={pending}
          onConfirm={finishDeletion}
          onCancel={() => setConfirming(null)}
        />
      )}
    </section>
  );
};

const AdminUsers = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const location = useLocation();
  const navigate = useNavigate();
  const filters = readListFilters(searchParams);
  // Set by User Details after a completed deletion; cleared when dismissed or when the filters change.
  const deletionNotice = getDeletionNotice(location.state);
  const dismissNotice = () =>
    navigate({ pathname: location.pathname, search: location.search }, { replace: true, state: null });
  const requestQuery = buildUserListQuery({ ...filters, pageSize: DEFAULT_PAGE_SIZE });
  const [reloadCount, setReloadCount] = useState(0);
  const requestKey = `${requestQuery}#${reloadCount}`;
  // { key, data, error } for the most recent finished request.
  const [result, setResult] = useState({ key: null, data: null, error: null });

  useEffect(() => {
    let active = true;
    fetchAdminUsers(requestQuery)
      .then((data) => {
        if (!active) return;
        setResult(
          Array.isArray(data?.items)
            ? { key: requestKey, data, error: null }
            : { key: requestKey, data: null, error: new AdminUsersRequestError(200, 'INVALID_RESPONSE') }
        );
      })
      .catch((error) => {
        // RequestErrorPanel handles sign-out for an expired session (401).
        if (active) setResult({ key: requestKey, data: null, error });
      });
    return () => {
      active = false;
    };
  }, [requestKey, requestQuery]);

  const loading = result.key !== requestKey;
  const data = result.data;
  const filtersActive = hasActiveFilters(filters);
  const loadedItems = Array.isArray(data?.items) ? data.items : [];
  const isSinglePage = data ? data.total === loadedItems.length : true;
  const activeCount = loadedItems.filter((user) => !user.disabled).length;
  const missingProfileCount = loadedItems.filter((user) => !user.is_admin && user.profile_status === 'missing').length;
  const adminCount = loadedItems.filter((user) => user.is_admin).length;

  const updateFilters = (changes) => setSearchParams(buildListSearchParams({ ...filters, page: 1, ...changes }));
  const clearFilters = () => setSearchParams(new URLSearchParams());
  const retry = () => setReloadCount((n) => n + 1);

  const handleSearch = (event) => {
    event.preventDefault();
    const value = new FormData(event.currentTarget).get('search');
    updateFilters({ search: normaliseSearch(typeof value === 'string' ? value : '') });
  };

  let content;
  if (loading && !data) {
    content = <LoadingBlock label="Loading accounts…" />;
  } else if (!loading && result.error) {
    content = <RequestErrorPanel error={result.error} onRetry={retry} />;
  } else if (data) {
    const { from, to } = getPageRange({ page: data.page, pageSize: data.page_size, total: data.total });
    const items = data.items;

    content = (
      <div className={`space-y-4 transition-opacity ${loading ? 'opacity-60' : ''}`} aria-busy={loading}>
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-slate-600" aria-live="polite">
          <p>
            {data.total === 0
              ? 'No accounts to show.'
              : (
                <>
                  Showing <span className="font-semibold text-slate-900">{from}–{to}</span> of{' '}
                  <span className="font-semibold text-slate-900">{data.total}</span> account{data.total === 1 ? '' : 's'}
                  {filtersActive ? ' matching your search or filters' : ''}.
                </>
              )}
            {loading && <span className="ml-2 font-medium text-blue-700">Updating…</span>}
          </p>
          {items.length > 0 && (
            <p className="hidden text-xs text-slate-400 md:block">Select View to inspect full account details</p>
          )}
        </div>

        {items.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
            <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-500">
              <AdminIcon name="users" className="h-6 w-6" />
            </div>
            <h2 className="font-semibold text-slate-900">
              {data.total > 0 ? 'No accounts on this page' : filtersActive ? 'No accounts match your search or filters' : 'No accounts found'}
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              {data.total > 0 ? 'Go back to the first page to see the results.' : filtersActive ? 'Try a different search or clear the filters.' : 'No Firebase Authentication accounts were returned.'}
            </p>
            {(filtersActive || data.total > 0) && (
              <button
                type="button"
                onClick={data.total > 0 ? () => updateFilters({}) : clearFilters}
                className="mt-4 rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-blue-600 cursor-pointer"
              >
                {data.total > 0 ? 'Go to first page' : 'Clear search and filters'}
              </button>
            )}
          </div>
        ) : (
          <>
            {/* Desktop table */}
            <div className="hidden overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs md:block">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <caption className="sr-only">Accounts, newest registration first</caption>
                <thead className="bg-slate-50/80 text-left text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-500">
                  <tr>
                    <th scope="col" className="px-5 py-3.5">Account</th>
                    <th scope="col" className="px-4 py-3.5">Type / Profile</th>
                    <th scope="col" className="px-4 py-3.5">Status</th>
                    <th scope="col" className="px-4 py-3.5">Registered</th>
                    <th scope="col" className="px-4 py-3.5">Last sign-in</th>
                    <th scope="col" className="px-5 py-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((user) => (
                    <tr key={user.uid} className="align-middle transition hover:bg-slate-50/80">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-3">
                          <AccountAvatar user={user} />
                          <div className="min-w-0">
                            <p className={`font-semibold ${user.name ? 'text-slate-900' : 'italic text-slate-500'}`}>
                              {user.name || 'No name recorded'}
                            </p>
                            <p className="wrap-anywhere text-xs text-slate-500">{user.email || 'No email address'}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <AccountTypeBadges user={user} profileMissing={user.profile_status === 'missing'} />
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <StatusDot disabled={user.disabled} />
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-xs text-slate-600">{formatDateTime(user.created_at)}</td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-xs text-slate-600">
                        {user.last_sign_in_at ? formatDateTime(user.last_sign_in_at) : <span className="italic text-slate-400">Never</span>}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <Link to={`/admin/users/${encodeURIComponent(user.uid)}`} state={{ from: location.search }} className={detailsLinkClasses}>
                          View<span className="sr-only"> details for {user.email || user.name || 'this account'}</span>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Mobile cards */}
            <ul className="space-y-3 md:hidden">
              {items.map((user) => (
                <li key={user.uid} className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <div className="flex items-center gap-3">
                    <AccountAvatar user={user} />
                    <div className="min-w-0">
                      <p className={`font-semibold ${user.name ? 'text-slate-900' : 'italic text-slate-500'}`}>
                        {user.name || 'No name recorded'}
                      </p>
                      <p className="wrap-anywhere text-sm text-slate-500">{user.email || 'No email address'}</p>
                    </div>
                  </div>
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                    <AccountBadges user={user} profileMissing={user.profile_status === 'missing'} />
                  </div>
                  <p className="mt-3 text-xs text-slate-500">Registered {formatDateTime(user.created_at)}</p>
                  <Link
                    to={`/admin/users/${encodeURIComponent(user.uid)}`}
                    state={{ from: location.search }}
                    className={`${detailsLinkClasses} -ml-3 mt-2`}
                  >
                    View details<span className="sr-only"> for {user.email || user.name || 'this account'}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </>
        )}

        {data.total > 0 && (
          <Pagination page={data.page} totalPages={data.total_pages} onPage={(page) => updateFilters({ page })} />
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <section aria-labelledby="admin-users-title">
        <h2 id="admin-users-title" className="text-2xl font-bold tracking-tight text-slate-900">Accounts</h2>
        <p className="mt-1 text-sm text-slate-600">
          Student and administrator accounts, newest registration first. Open an account to inspect details or manage access.
        </p>
      </section>

      {data && (
        <section aria-label="Account summary" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard
            label="Total accounts"
            value={data.total}
            subtitle={filtersActive ? 'Matching current filters' : 'All registered users'}
            highlighted
          />
          <KpiCard
            label="Active accounts"
            value={activeCount}
            subtitle={isSinglePage ? 'Enabled sign-in access' : 'Enabled on this page'}
            accent="text-emerald-600"
          />
          <KpiCard
            label="Incomplete profiles"
            value={missingProfileCount}
            subtitle={isSinglePage ? 'Students needing onboarding' : 'Missing on this page'}
            accent="text-amber-600"
          />
          <KpiCard
            label="Administrators"
            value={adminCount}
            subtitle={isSinglePage ? 'Portal managers' : 'Admins on this page'}
            accent="text-indigo-600"
          />
        </section>
      )}

      {deletionNotice && (
        <div role="status" className={`flex flex-col gap-3 rounded-xl border p-4 text-sm sm:flex-row sm:items-start sm:justify-between ${FEEDBACK_TONES[deletionNotice.tone] ?? FEEDBACK_TONES.info}`}>
          <div>
            <p className="font-semibold">{deletionNotice.title}</p>
            <p className="mt-1">{deletionNotice.message}</p>
          </div>
          <button type="button" onClick={dismissNotice} className={`${smallButtonClasses} self-start`}>
            Dismiss
          </button>
        </div>
      )}

      <IncompleteDeletionsPanel />

      <form role="search" onSubmit={handleSearch} className="space-y-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-[1.8fr_0.9fr_0.9fr_0.9fr]">
          <div>
            <label htmlFor="admin-users-search" className="sr-only">
              Search by name or email
            </label>
            <div className="flex gap-2">
              <input
                key={filters.search}
                id="admin-users-search"
                name="search"
                type="search"
                defaultValue={filters.search}
                maxLength={MAX_SEARCH_LENGTH}
                placeholder="Search by name or email (e.g. aisyah or @example.com)..."
                className="h-10 min-w-0 flex-1 rounded-lg border border-slate-200 bg-white px-3.5 text-sm text-slate-800 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
              <button
                type="submit"
                className="h-10 shrink-0 rounded-lg bg-[#0f172a] px-4 text-sm font-semibold text-white transition hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 cursor-pointer"
              >
                Search
              </button>
            </div>
          </div>
          <SelectFilter id="admin-users-type" label="Student type" value={filters.studentType}
            options={STUDENT_TYPE_FILTERS} allLabel="All types"
            onChange={(value) => updateFilters({ studentType: value })} />
          <SelectFilter id="admin-users-status" label="Account status" value={filters.status}
            options={STATUS_FILTERS} allLabel="All statuses"
            onChange={(value) => updateFilters({ status: value })} />
          <SelectFilter id="admin-users-profile" label="Student profile" value={filters.profile}
            options={PROFILE_FILTERS} allLabel="All profiles"
            onChange={(value) => updateFilters({ profile: value })} />
        </div>
        {filtersActive && (
          <button
            type="button"
            onClick={clearFilters}
            className="text-xs font-semibold text-blue-700 hover:underline focus-visible:outline-2 focus-visible:outline-blue-600 cursor-pointer"
          >
            Clear search and filters
          </button>
        )}
      </form>

      {data && data.complete === false && (
        <div role="note" className="flex gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <AdminIcon name="alert" className="mt-0.5 h-5 w-5 shrink-0" />
          <p>
            <span className="font-semibold">Results may be incomplete.</span> More than {data.account_limit} accounts
            exist; only the first {data.scanned_accounts} returned by Firebase were searched, filtered and sorted.
          </p>
        </div>
      )}

      {content}
    </div>
  );
};

export default AdminUsers;
