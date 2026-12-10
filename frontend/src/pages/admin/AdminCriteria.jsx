// frontend/src/pages/admin/AdminCriteria.jsx
//
// M5 — Programme Criteria (Admin Batch 2): the structured eligibility rules of every programme side by side, with the
// original (retired) minimum-grade criteria for comparison. Read-only overview (GET /api/admin/criteria); rules are
// edited on each programme's page with the form editor. Editing the original criteria stays disabled (M5-1: an owner
// decision; they no longer drive any student recommendation since Student Batch 3).
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { RuleStateBadge, StatusBadge } from '../../components/admin/ProgrammeBadges';
import { fetchCriteriaOverview } from '../../utils/adminProgrammesApi';
import { RULE_STATE_FILTERS, describeProgrammeRequestError, getRuleStateLabel, programmeDetailPath } from '../../utils/adminProgrammes';
import { TableScroller } from '../../components/admin/AdminUi';
import { formatIntake, humanise } from '../../utils/adminLabels';
import { LoadingBlock, RequestErrorPanel } from './AdminUsers';

const select = 'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm';

const AdminCriteria = () => {
  const [reload, setReload] = useState(0);
  const [state, setState] = useState({ key: null, data: null, error: null });
  const [filters, setFilters] = useState({ search: '', ruleState: '', status: 'active', attention: false });

  useEffect(() => {
    let active = true;
    fetchCriteriaOverview()
      .then((data) => { if (active) setState({ key: reload, data, error: null }); })
      .catch((error) => { if (active) setState({ key: reload, data: null, error }); });
    return () => { active = false; };
  }, [reload]);

  if (state.key !== reload) return <LoadingBlock label="Loading criteria…" />;
  if (state.error) return <RequestErrorPanel error={state.error} describe={describeProgrammeRequestError} onRetry={() => setReload((n) => n + 1)} />;

  const { data } = state;
  const needle = filters.search.trim().toLowerCase();
  const items = data.items.filter((item) => (!needle || `${item.title} ${item.programme_code ?? ''} ${item.program_id}`.toLowerCase().includes(needle))
    && (!filters.ruleState || item.rule_state === filters.ruleState)
    && (!filters.status || item.status === filters.status)
    && (!filters.attention || item.error_count || item.unresolved_count || item.rule_state !== 'RULES_PROVISIONAL'));

  return (
    <div className="space-y-6">
      <section className="space-y-1">
        <h2 className="text-lg font-bold text-slate-900">Programme criteria</h2>
        <p className="text-sm text-slate-600">
          Detailed eligibility rules across programmes; students' recommendations and preparation plans use these
          rules. Open a programme to edit its rules with the form editor. The original minimum-grade criteria are
          shown for comparison only: they are no longer used for students and cannot be edited here.
        </p>
      </section>
      <section className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {Object.entries(data.rule_states).filter(([, n]) => n > 0).map(([stateName, n]) => (
          <div key={stateName} className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{getRuleStateLabel(stateName)}</p>
            <p className="text-2xl font-bold text-slate-900">{n}</p>
          </div>
        ))}
        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">With unresolved items</p>
          <p className="text-2xl font-bold text-amber-700">{data.with_unresolved}</p>
        </div>
      </section>
      <section className="flex flex-wrap items-end gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <input type="search" aria-label="Search programmes" placeholder="Title, code or ID" value={filters.search}
          onChange={(e) => setFilters({ ...filters, search: e.target.value })} className={`${select} w-full min-w-0 sm:w-64`} />
        <select aria-label="Rule state" value={filters.ruleState} onChange={(e) => setFilters({ ...filters, ruleState: e.target.value })} className={select}>
          <option value="">All rule states</option>
          {RULE_STATE_FILTERS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
        <select aria-label="Status" value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })} className={select}>
          <option value="">Active and archived</option><option value="active">Active</option><option value="archived">Archived</option>
        </select>
        <label className="inline-flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={filters.attention} onChange={(e) => setFilters({ ...filters, attention: e.target.checked })} />
          Needs attention (not provisional, unresolved or invalid)
        </label>
      </section>
      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <TableScroller label="Programme criteria" minWidth="64rem">
        <table className="w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
            <tr><th className="px-3 py-3">Programme</th><th className="px-3 py-3">Rules</th><th className="px-3 py-3">Pathways</th>
              <th className="px-3 py-3">Other conditions</th><th className="px-3 py-3">To resolve</th><th className="px-3 py-3">Confirmed for intakes?</th>
              <th className="px-3 py-3">Original criteria (read-only)</th><th className="px-3 py-3"><span className="sr-only">Open</span></th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((item) => (
              <tr key={item.program_id}>
                <td className="px-3 py-2">
                  <p className="font-semibold text-slate-900">{item.title}</p>
                  <p className="text-xs text-slate-500">{item.programme_code ?? '—'} · {item.level} <StatusBadge status={item.status} /></p>
                </td>
                <td className="px-3 py-2"><RuleStateBadge state={item.rule_state} missing={item.revision == null && item.error_count === 0 && item.rule_state === 'RULES_UNVERIFIED'} />
                  {item.revision && <span className="block text-xs text-slate-500">rev. {item.revision}</span>}
                  {item.error_count > 0 && <span className="block text-xs text-red-700">{item.error_count} validation errors</span>}</td>
                <td className="px-3 py-2">{item.pathway_count}{item.min_credits.length ? <span className="block text-xs text-slate-500">min credits {item.min_credits.join('/')}</span> : null}</td>
                <td className="px-3 py-2 text-xs">{item.condition_kinds.map(humanise).join(', ') || '—'}{item.has_bridging ? '; bridging' : ''}</td>
                <td className="px-3 py-2">{item.unresolved_count || '—'}</td>
                <td className="px-3 py-2 text-xs">{item.applicability_status === 'confirmed' ? 'Confirmed' : item.applicability_status ? 'Not confirmed' : '—'}<span className="block text-slate-500">{item.applicability_intakes.map(formatIntake).join(', ')}</span></td>
                <td className="px-3 py-2 text-xs text-slate-600">{item.legacy.min_spm_credits} credits; Maths {item.legacy.min_math_grade}, BM {item.legacy.min_bm_grade}, English {item.legacy.min_bi_grade}{item.legacy.requires_science ? '; science' : ''}</td>
                <td className="whitespace-nowrap px-3 py-2 text-right"><Link to={programmeDetailPath(item.program_id)} className="font-semibold text-blue-700 hover:underline">Edit rules</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
        </TableScroller>
        {items.length === 0 && <p className="p-6 text-center text-sm text-slate-600">No programmes match.</p>}
      </section>
    </div>
  );
};

export default AdminCriteria;
