// frontend/src/pages/admin/AdminProgrammes.jsx
//
// Admin "Manage Programmes" list (Admin Batch 1). Data comes from GET /api/admin/programs (require_admin): every
// valid programme, archived included, with its structured rule state; invalid documents are listed by ID only.
// Search and filters live in the page URL so they survive opening a programme and coming back. Editing, archiving
// and reactivation are on the Programme Details page.
import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import AdminIcon from '../../components/admin/AdminIcons';
import { fetchAdminProgrammes } from '../../utils/adminProgrammesApi';
import {
  LEVEL_FILTERS,
  MAX_SEARCH_LENGTH,
  PROGRAMME_STATUS_FILTERS,
  RULE_STATE_FILTERS,
  buildProgrammeListQuery,
  buildProgrammeSearchParams,
  describeProgrammeRequestError,
  hasActiveProgrammeFilters,
  normaliseSearch,
  programmeDetailPath,
  readProgrammeFilters,
} from '../../utils/adminProgrammes';
import { LoadingBlock, RequestErrorPanel } from './AdminUsers';
import { RuleStateBadge, StatusBadge } from '../../components/admin/ProgrammeBadges';
import { TableScroller } from '../../components/admin/AdminUi';
import { formatIntake } from '../../utils/adminLabels';

const SelectFilter = ({ id, label, value, options, allLabel, onChange }) => (
  <div className="min-w-0">
    <label htmlFor={id} className="mb-1 block text-xs font-semibold text-slate-600">{label}</label>
    <select
      id={id}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
    >
      <option value="">{allLabel}</option>
      {options.map((option) => (
        <option key={option.value} value={option.value}>{option.label}</option>
      ))}
    </select>
  </div>
);

const SummaryTile = ({ label, value, tone = 'text-slate-900' }) => (
  <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
    <p className={`mt-1 text-2xl font-bold ${tone}`}>{value}</p>
  </div>
);

const AdminProgrammes = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const filters = readProgrammeFilters(searchParams);
  const query = buildProgrammeListQuery(filters);
  const [searchText, setSearchText] = useState(filters.search);
  const [reload, setReload] = useState(0);
  const [state, setState] = useState({ key: null, data: null, error: null });
  const requestKey = `${query}#${reload}`;

  useEffect(() => {
    let active = true;
    fetchAdminProgrammes(query)
      .then((data) => {
        if (active) setState({ key: requestKey, data, error: null });
      })
      .catch((error) => {
        if (active) setState({ key: requestKey, data: null, error });
      });
    return () => {
      active = false;
    };
  }, [query, requestKey]);

  const setFilters = (changes) => setSearchParams(buildProgrammeSearchParams({ ...filters, ...changes }));
  const loading = state.key !== requestKey;
  const data = loading ? null : state.data;
  const institutes = [...new Set((data?.items ?? []).map((item) => item.institute).filter(Boolean))].sort();
  if (filters.institute && !institutes.includes(filters.institute)) institutes.push(filters.institute);

  return (
    <div className="space-y-6">
      <section className="space-y-1">
        <h2 className="text-lg font-bold text-slate-900">Programme catalogue</h2>
        <p className="text-sm text-slate-600">
          All programmes in Firestore, including archived ones. Programmes are archived, never deleted. Changes are
          available only when the backend runs with the local Firebase emulators.
        </p>
      </section>

      {data && (
        <section aria-label="Catalogue summary" className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <SummaryTile label="Active" value={data.counts.active} tone="text-emerald-700" />
          <SummaryTile label="Archived" value={data.counts.archived} tone="text-slate-700" />
          <SummaryTile label="Provisional rules" value={data.counts.rule_states.RULES_PROVISIONAL} tone="text-blue-700" />
          <SummaryTile label="Incomplete rules" value={data.counts.rule_states.RULES_INCOMPLETE} tone="text-amber-700" />
        </section>
      )}

      {data && data.invalid_ids.length > 0 && (
        <section role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
          <p className="flex items-center gap-2 font-semibold">
            <AdminIcon name="alert" className="h-5 w-5" />
            {data.invalid_ids.length} programme document{data.invalid_ids.length === 1 ? ' does' : 's do'} not match the programme schema
          </p>
          <p className="mt-1">
            These documents are hidden from students and cannot be edited here: {data.invalid_ids.join(', ')}.
          </p>
        </section>
      )}

      <form
        role="search"
        onSubmit={(event) => {
          event.preventDefault();
          setFilters({ search: normaliseSearch(searchText) });
        }}
        className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6"
      >
        <div className="min-w-0 sm:col-span-2">
          <label htmlFor="programme-search" className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
            Search
          </label>
          <div className="flex gap-2">
            <input
              id="programme-search"
              type="search"
              value={searchText}
              maxLength={MAX_SEARCH_LENGTH}
              onChange={(event) => setSearchText(event.target.value)}
              placeholder="Title, code, ID or institute"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
            />
            <button type="submit" className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-bold text-white transition hover:bg-blue-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 cursor-pointer">
              Search
            </button>
          </div>
        </div>
        <SelectFilter id="filter-level" label="Level" value={filters.level} options={LEVEL_FILTERS} allLabel="All levels"
          onChange={(level) => setFilters({ level })} />
        <SelectFilter id="filter-status" label="Status" value={filters.status} options={PROGRAMME_STATUS_FILTERS}
          allLabel="All statuses" onChange={(status) => setFilters({ status })} />
        <SelectFilter id="filter-institute" label="Institute" value={filters.institute}
          options={institutes.map((value) => ({ value, label: value }))} allLabel="All institutes"
          onChange={(institute) => setFilters({ institute })} />
        <SelectFilter id="filter-rules" label="Eligibility rules" value={filters.ruleState} options={RULE_STATE_FILTERS}
          allLabel="All rule states" onChange={(ruleState) => setFilters({ ruleState })} />
        {hasActiveProgrammeFilters(filters) && (
          <div className="sm:col-span-2 lg:col-span-4 xl:col-span-6">
            <button
              type="button"
              onClick={() => {
                setSearchText('');
                setSearchParams(new URLSearchParams());
              }}
              className="text-sm font-semibold text-blue-700 hover:underline cursor-pointer"
            >
              Clear search and filters
            </button>
          </div>
        )}
      </form>

      {loading && <LoadingBlock label="Loading programmes…" />}
      {!loading && state.error && (
        <RequestErrorPanel error={state.error} describe={describeProgrammeRequestError}
          onRetry={() => setReload((n) => n + 1)} />
      )}
      {data && (
        <section aria-labelledby="programme-list-title" className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <h2 id="programme-list-title" className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700">
            {data.count} programme{data.count === 1 ? '' : 's'}
            {hasActiveProgrammeFilters(filters) ? ' match the filters' : ''}
          </h2>
          {data.count === 0 ? (
            <p className="p-8 text-center text-sm text-slate-600">No programmes match. Change the search or filters.</p>
          ) : (
            <TableScroller label="Programmes" minWidth="56rem">
              <table className="w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th scope="col" className="w-[34%] px-4 py-3">Programme</th>
                    <th scope="col" className="px-4 py-3">Code</th>
                    <th scope="col" className="px-4 py-3">Level</th>
                    <th scope="col" className="px-4 py-3">Intakes</th>
                    <th scope="col" className="px-4 py-3">Eligibility rules</th>
                    <th scope="col" className="px-4 py-3">Status</th>
                    <th scope="col" className="px-4 py-3"><span className="sr-only">Open</span></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((item) => (
                    <tr key={item.program_id} className={item.status === 'archived' ? 'bg-slate-50/60' : ''}>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-slate-900" title={`Programme ID: ${item.program_id}`}>{item.title}</p>
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        {item.programme_code ?? '—'}
                        {item.institute && <span className="block text-xs text-slate-500">{item.institute}</span>}
                      </td>
                      <td className="px-4 py-3 text-slate-700">{item.level}</td>
                      <td className="px-4 py-3 text-slate-700">
                        {item.application_intakes?.length
                          ? item.application_intakes.map((token) => <span key={token} className="block whitespace-nowrap">{formatIntake(token)}</span>)
                          : <span className="text-amber-700">None recorded</span>}
                      </td>
                      <td className="px-4 py-3"><RuleStateBadge state={item.rule_state} missing={item.rules_present === false} /></td>
                      <td className="px-4 py-3"><StatusBadge status={item.status} /></td>
                      <td className="whitespace-nowrap px-4 py-3 text-right">
                        <Link
                          to={programmeDetailPath(item.program_id)}
                          className="inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-sm font-semibold text-blue-700 transition hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-blue-600"
                        >
                          Open<span className="sr-only"> {item.title}</span>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableScroller>
          )}
        </section>
      )}
    </div>
  );
};

export default AdminProgrammes;
