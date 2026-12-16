// frontend/src/pages/admin/AdminProgrammeDrafts.jsx
//
// Programme drafts (Admin Batch 2): list, and create a new validated draft. Drafts live in their own collection,
// which no public API, recommender, RAG code or browser client reads. Publication is gated (see Draft Details).
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import DraftRecordForm from '../../components/admin/DraftRecordForm';
import RulesEditor from '../../components/admin/RulesEditor';
import { Badge, RuleStateBadge } from '../../components/admin/ProgrammeBadges';
import { ADMIN_DRAFTS_PATH as DRAFTS_PATH } from '../../components/admin/adminNavigation';
import {
  checkDraftEligibility,
  createProgrammeDraft,
  fetchProgrammeDrafts,
  loadDraftReference,
} from '../../utils/adminProgrammesApi';
import { checkReason, describeProgrammeRequestError, describeWriteError, formatDateTime, isValidProgramId } from '../../utils/adminProgrammes';
import { currentRules, emptyEligibility, startRulesState } from '../../utils/eligibilityForm';
import { suggestProgrammeId } from '../../utils/adminLabels';
import { TableScroller } from '../../components/admin/AdminUi';
import { LoadingBlock, RequestErrorPanel } from './AdminUsers';
import { CheckResult, ErrorList, ReasonField } from './AdminProgrammeDetail';

const primaryButton = 'inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-bold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer';
const secondaryButton = 'rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:opacity-50 cursor-pointer';

const CreateDraft = ({ reference, onCancel }) => {
  const navigate = useNavigate();
  const [programId, setProgramId] = useState('');
  // The template's program_id is left out: the ID is entered separately and must equal the draft ID.
  const [record, setRecord] = useState(() => Object.fromEntries(
    Object.entries(reference.template.record).filter(([name]) => name !== 'program_id')));
  const [rules, setRules] = useState(null);
  const [reason, setReason] = useState('');
  const [errors, setErrors] = useState([]);
  const [check, setCheck] = useState(null);
  const [pending, setPending] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    const current = rules ? currentRules(rules) : { value: null, error: null };
    const found = [
      ...(isValidProgramId(programId) ? [] : ['Programme ID: lowercase letters, digits and single underscores, for example unikl_miit_diploma_new.']),
      ...(current.error ? [current.error] : []),
      ...(checkReason(reason) ? [checkReason(reason)] : []),
    ];
    setErrors(found);
    if (found.length) return;
    setPending(true);
    try {
      await createProgrammeDraft(programId, record, current.value, reason);
      navigate(`${DRAFTS_PATH}/${encodeURIComponent(programId)}`);
    } catch (error) {
      const info = describeWriteError(error);
      setErrors([info.title, info.message, ...info.reasons]);
    } finally {
      setPending(false);
    }
  };

  const runCheck = async () => {
    const current = currentRules(rules);
    if (current.error) {
      setErrors([current.error]);
      return;
    }
    try {
      setCheck(await checkDraftEligibility(null, current.value));
    } catch (error) {
      const info = describeWriteError(error);
      setErrors([info.title, ...info.reasons]);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-6 rounded-2xl border border-blue-200 bg-white p-5 shadow-sm">
      <h2 className="text-base font-bold text-slate-900">New programme draft</h2>
      <div className="rounded-xl border border-slate-200 p-4">
        <label htmlFor="draft-program-id" className="block text-sm font-medium text-slate-700">Programme ID<span className="ml-0.5 text-red-600" aria-hidden="true">*</span></label>
        <p className="text-xs text-slate-600">A permanent identifier (lowercase letters, digits and underscores). It cannot be changed later. Fill in the title, institute and level below, then use the suggestion if it suits.</p>
        <div className="mt-1 flex flex-col gap-2 sm:flex-row">
          <input id="draft-program-id" value={programId} disabled={pending} onChange={(e) => setProgramId(e.target.value.trim())}
            placeholder="unikl_miit_diploma_example" className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm" />
          <button type="button" className={secondaryButton} disabled={pending || !record.title}
            onClick={() => setProgramId(suggestProgrammeId(record))}>Suggest from title</button>
        </div>
        {programId && !isValidProgramId(programId) && <p className="mt-1 text-xs text-red-700">Use lowercase letters, digits and single underscores only.</p>}
        {isValidProgramId(programId) && reference.takenIds.has(programId) && <p className="mt-1 text-xs text-red-700">This ID is already used by a programme or draft.</p>}
        {isValidProgramId(programId) && !reference.takenIds.has(programId) && <p className="mt-1 text-xs text-emerald-700">This ID is not in use (checked again when you save).</p>}
      </div>
      <DraftRecordForm record={record} onChange={setRecord} reference={reference.template} programmes={reference.programmes} disabled={pending} />
      <section className="space-y-3">
        <h3 className="text-sm font-bold text-slate-900">Structured eligibility rules (optional now; required before publication)</h3>
        {!rules ? (
          <button type="button" className={secondaryButton} disabled={pending}
            onClick={() => setRules(startRulesState(emptyEligibility(new Date().toISOString().slice(0, 10))))}>Add rules</button>
        ) : (
          <>
            <RulesEditor state={rules} onChange={(next) => { setRules(next); setCheck(null); }} original={null}
              subjects={reference.subjects} intakeTokens={reference.template.intake_tokens} disabled={pending} />
            <div className="flex gap-2">
              <button type="button" className={secondaryButton} disabled={pending} onClick={runCheck}>Check rules without saving</button>
              <button type="button" className={secondaryButton} disabled={pending} onClick={() => { setRules(null); setCheck(null); }}>Remove rules</button>
            </div>
            <CheckResult check={check} />
          </>
        )}
      </section>
      <ReasonField id="draft-create-reason" value={reason} onChange={setReason} disabled={pending} />
      <ErrorList errors={errors} />
      <div className="flex justify-end gap-3">
        <button type="button" className={secondaryButton} disabled={pending} onClick={onCancel}>Cancel</button>
        <button type="submit" className={primaryButton} disabled={pending}>{pending ? 'Saving…' : 'Create draft'}</button>
      </div>
    </form>
  );
};

const AdminProgrammeDrafts = () => {
  const [showWithdrawn, setShowWithdrawn] = useState(false);
  const [reload, setReload] = useState(0);
  const [state, setState] = useState({ key: null, data: null, error: null });
  const [reference, setReference] = useState(null);
  const [creating, setCreating] = useState(false);
  const key = `${showWithdrawn}#${reload}`;

  useEffect(() => {
    let active = true;
    fetchProgrammeDrafts(showWithdrawn)
      .then((data) => { if (active) setState({ key, data, error: null }); })
      .catch((error) => { if (active) setState({ key, data: null, error }); });
    return () => { active = false; };
  }, [showWithdrawn, key]);

  const startCreate = async () => {
    try {
      setReference(await loadDraftReference());
      setCreating(true);
    } catch (error) {
      setState({ key, data: null, error });
    }
  };

  if (state.key !== key) return <LoadingBlock label="Loading drafts…" />;
  if (state.error) {
    return <RequestErrorPanel error={state.error} describe={describeProgrammeRequestError} onRetry={() => setReload((n) => n + 1)} />;
  }
  const { items, writes_enabled: writable } = state.data;

  return (
    <div className="space-y-6">
      <section className="space-y-2">
        <h2 className="text-lg font-bold text-slate-900">Programme drafts</h2>
        <p className="text-sm text-slate-600">
          Prepare new programmes safely. Drafts are never shown to students or used for recommendations until they are
          published.
        </p>
        <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          <strong>Publishing is controlled.</strong> A draft can be published only when its record and its verified or
          provisional eligibility rules pass every check, and you confirm its programme ID and code. A published programme
          appears immediately in student recommendations, preparation plans and assessment questions. The protected T101
          (MESTECH Diploma in Nursing) record cannot be created here.
        </p>
        {!writable && <p className="text-sm text-slate-700">Read-only: drafts can be changed only on the local development setup (Firebase emulators).</p>}
      </section>
      {creating && reference ? (
        <CreateDraft reference={reference} onCancel={() => setCreating(false)} />
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
          {writable ? <button type="button" className={primaryButton} onClick={startCreate}>New draft</button> : <span />}
          <label className="inline-flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={showWithdrawn} onChange={(e) => setShowWithdrawn(e.target.checked)} />
            Show withdrawn and published drafts
          </label>
        </div>
      )}
      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        {items.length === 0 ? (
          <p className="p-8 text-center text-sm text-slate-600">No drafts.</p>
        ) : (
          <TableScroller label="Programme drafts" minWidth="52rem">
          <table className="w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr><th className="px-4 py-3">Draft</th><th className="px-4 py-3">Code</th><th className="px-4 py-3">Draft status</th>
                <th className="px-4 py-3">Validation</th><th className="px-4 py-3">Eligibility rules</th><th className="px-4 py-3">Updated</th>
                <th className="px-4 py-3"><span className="sr-only">Open</span></th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((item) => (
                <tr key={item.draft_id}>
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-900" title={`Programme ID: ${item.draft_id}`}>{item.title || '(untitled)'}</p>
                  </td>
                  <td className="px-4 py-3">{item.programme_code ?? '—'}{item.institute ? ` · ${item.institute}` : ''}</td>
                  <td className="px-4 py-3">{item.draft_status === 'withdrawn' ? <Badge>Withdrawn</Badge>
                    : item.draft_status === 'published' ? <Badge tone="success">Published</Badge> : <Badge tone="info">Draft</Badge>}</td>
                  <td className="px-4 py-3">
                    {item.draft_status !== 'draft' ? <span className="text-xs text-slate-500">Not checked</span>
                      : item.valid ? <Badge tone="success">Complete</Badge> : <Badge tone="warning">Needs changes</Badge>}
                  </td>
                  <td className="px-4 py-3"><RuleStateBadge state={item.rule_state} missing={item.rules_present === false} /></td>
                  <td className="px-4 py-3 text-slate-600">{formatDateTime(item.updated_at)}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-right">
                    <Link to={`${DRAFTS_PATH}/${encodeURIComponent(item.draft_id)}`} className="font-semibold text-blue-700 hover:underline">Open</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </TableScroller>
        )}
      </section>
    </div>
  );
};

export default AdminProgrammeDrafts;
