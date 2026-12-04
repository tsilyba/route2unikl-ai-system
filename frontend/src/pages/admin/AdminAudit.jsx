// frontend/src/pages/admin/AdminAudit.jsx
//
// Change History (Admin Batch 2): every programme and draft change (GET /api/admin/audit), newest first, with search
// and filters kept in the page URL. Entries never contain an administrator uid (only "by you" / "by another
// administrator") or field values; open the programme for its current content.
import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ADMIN_DRAFTS_PATH } from '../../components/admin/adminNavigation';
import { fetchCombinedAudit } from '../../utils/adminProgrammesApi';
import {
  describeProgrammeRequestError,
  formatDateTime,
  getOperationLabel,
  getRuleStateLabel,
  isIsoDate,
  normaliseSearch,
  programmeDetailPath,
} from '../../utils/adminProgrammes';
import { humanise } from '../../utils/adminLabels';
import { LoadingBlock, RequestErrorPanel } from './AdminUsers';

const OPERATIONS = ['update_details', 'update_resources', 'update_intakes', 'update_eligibility', 'archive', 'reactivate',
  'create_draft', 'update_draft', 'withdraw_draft'];
const control = 'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm';

const readFilters = (params) => ({
  search: normaliseSearch(params.get('search') ?? ''),
  operation: OPERATIONS.includes(params.get('operation')) ? params.get('operation') : '',
  target: ['programme', 'draft'].includes(params.get('target')) ? params.get('target') : '',
  mine: params.get('mine') === 'true',
  since: isIsoDate(params.get('since')) ? params.get('since') : '',
  until: isIsoDate(params.get('until')) ? params.get('until') : '',
});

const toParams = (filters) => {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value === true) params.set(key, 'true');
    else if (value) params.set(key, value);
  }
  return params;
};

const AdminAudit = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const filters = readFilters(searchParams);
  const query = toParams(filters).toString();
  const [searchText, setSearchText] = useState(filters.search);
  const [reload, setReload] = useState(0);
  const [state, setState] = useState({ key: null, data: null, error: null });
  const key = `${query}#${reload}`;

  useEffect(() => {
    let active = true;
    fetchCombinedAudit(query ? `?${query}` : '')
      .then((data) => { if (active) setState({ key, data, error: null }); })
      .catch((error) => { if (active) setState({ key, data: null, error }); });
    return () => { active = false; };
  }, [query, key]);

  const set = (changes) => setSearchParams(toParams({ ...filters, ...changes }));

  return (
    <div className="space-y-6">
      <section className="space-y-1">
        <h2 className="text-lg font-bold text-slate-900">Change history</h2>
        <p className="text-sm text-slate-600">Programme and draft changes made through the admin pages, newest first (at most 200 shown).</p>
      </section>
      <form role="search" onSubmit={(e) => { e.preventDefault(); set({ search: normaliseSearch(searchText) }); }}
        className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
        <div className="flex gap-2 sm:col-span-2">
          <input type="search" aria-label="Search" placeholder="Programme title, ID or reason" value={searchText} maxLength={100}
            onChange={(e) => setSearchText(e.target.value)} className={`${control} min-w-0 flex-1`} />
          <button type="submit" className="shrink-0 rounded-lg bg-blue-600 px-4 py-2 text-sm font-bold text-white cursor-pointer">Search</button>
        </div>
        <select aria-label="Change" value={filters.operation} onChange={(e) => set({ operation: e.target.value })} className={control}>
          <option value="">All changes</option>{OPERATIONS.map((o) => <option key={o} value={o}>{getOperationLabel(o)}</option>)}
        </select>
        <select aria-label="Record type" value={filters.target} onChange={(e) => set({ target: e.target.value })} className={control}>
          <option value="">Programmes and drafts</option><option value="programme">Programmes</option><option value="draft">Drafts</option>
        </select>
        <label className="text-xs font-semibold text-slate-600">From<input type="date" value={filters.since} onChange={(e) => set({ since: e.target.value })} className={`mt-1 block w-full ${control}`} /></label>
        <label className="text-xs font-semibold text-slate-600">To<input type="date" value={filters.until} onChange={(e) => set({ until: e.target.value })} className={`mt-1 block w-full ${control}`} /></label>
        <label className="inline-flex items-center gap-2 text-sm"><input type="checkbox" checked={filters.mine}
          onChange={(e) => set({ mine: e.target.checked })} />Only my changes</label>
        {query && <button type="button" onClick={() => { setSearchText(''); setSearchParams(new URLSearchParams()); }}
          className="text-sm font-semibold text-blue-700 hover:underline cursor-pointer">Clear filters</button>}
      </form>
      {state.key !== key && <LoadingBlock label="Loading change history…" />}
      {state.key === key && state.error && (
        <RequestErrorPanel error={state.error} describe={describeProgrammeRequestError} onRetry={() => setReload((n) => n + 1)} />
      )}
      {state.key === key && state.data && (
        <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <p className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700">
            {state.data.count} change{state.data.count === 1 ? '' : 's'}{state.data.truncated ? ' (showing the newest 200)' : ''}
          </p>
          {state.data.entries.length === 0 ? <p className="p-8 text-center text-sm text-slate-600">No changes match.</p> : (
            <ol className="divide-y divide-slate-100">
              {state.data.entries.map((entry) => (
                <li key={entry.operation_id} className="px-4 py-3 text-sm">
                  <p className="font-semibold text-slate-900">
                    {getOperationLabel(entry.operation)}
                    {' · '}
                    <Link className="text-blue-700 hover:underline"
                      to={entry.target === 'draft' ? `${ADMIN_DRAFTS_PATH}/${encodeURIComponent(entry.program_id)}` : programmeDetailPath(entry.program_id)}>
                      {entry.program_title ?? entry.program_id}
                    </Link>
                    <span className="font-normal text-slate-500"> · {formatDateTime(entry.recorded_at)} · {entry.by_you ? 'by you' : 'by another administrator'}</span>
                  </p>
                  <p className="text-slate-700">{entry.reason}</p>
                  <p className="text-xs text-slate-500">
                    {entry.target === 'draft' ? 'Draft' : 'Programme'} · fields: {entry.changed_fields.join(', ') || '—'}
                    {entry.status_before !== entry.status_after && ` · status ${entry.status_before ? humanise(entry.status_before) : 'none'} → ${humanise(entry.status_after)}`}
                    {entry.rule_state_before !== entry.rule_state_after && ` · rules ${getRuleStateLabel(entry.rule_state_before)} → ${getRuleStateLabel(entry.rule_state_after)}`}
                  </p>
                </li>
              ))}
            </ol>
          )}
        </section>
      )}
    </div>
  );
};

export default AdminAudit;
