// frontend/src/pages/admin/AdminProgrammeDraftDetail.jsx
//
// Draft Details (Admin Batch 2): view, edit (record and structured rules), check rules without saving, withdraw and
// (M5-2) publish a programme draft. Every change carries the version that was read and a reason, and is audited.
// Publication needs every readiness check to pass, the typed programme ID and code, and a confirmation dialog; the
// server repeats every check.
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import ConfirmDialog from '../../components/admin/ConfirmDialog';
import DraftRecordForm from '../../components/admin/DraftRecordForm';
import RulesEditor from '../../components/admin/RulesEditor';
import { Badge, RuleStateBadge } from '../../components/admin/ProgrammeBadges';
import { ADMIN_DRAFTS_PATH } from '../../components/admin/adminNavigation';
import {
  checkDraftEligibility,
  fetchProgrammeDraft,
  loadDraftReference,
  updateProgrammeDraft,
  publishProgrammeDraft,
  withdrawProgrammeDraft,
} from '../../utils/adminProgrammesApi';
import {
  AdminProgrammesRequestError,
  checkReason,
  describeProgrammeRequestError,
  describeWriteError,
  formatDateTime,
  isValidProgramId,
} from '../../utils/adminProgrammes';
import { currentRules, emptyEligibility, startRulesState } from '../../utils/eligibilityForm';
import { LoadingBlock, RequestErrorPanel } from './AdminUsers';
import { CheckResult, EligibilityView, ErrorList, Field, ReasonField, Section } from './AdminProgrammeDetail';
import { ExternalLink, TechnicalDetails } from '../../components/admin/AdminUi';
import { formatIntakes, gradeRequirement } from '../../utils/adminLabels';

const primaryButton = 'inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-bold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer';
const secondaryButton = 'rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:opacity-50 cursor-pointer';
const NOT_FOUND = new AdminProgrammesRequestError(404, 'DRAFT_NOT_FOUND');

const Editor = ({ draft, reference, onSaved, onCancel }) => {
  const [record, setRecord] = useState(() => ({ ...draft.record }));
  const [rules, setRules] = useState(() => (draft.eligibility ? {
    ...startRulesState(draft.eligibility), mode: draft.rules.errors.length ? 'json' : 'form' } : null));
  const [reason, setReason] = useState('');
  const [errors, setErrors] = useState([]);
  const [check, setCheck] = useState(null);
  const [pending, setPending] = useState(false);

  const runCheck = async () => {
    const current = currentRules(rules);
    if (current.error) return setErrors([current.error]);
    try {
      setCheck(await checkDraftEligibility(draft.draft_id, current.value));
    } catch (error) {
      const info = describeWriteError(error);
      setErrors([info.title, ...info.reasons]);
    }
    return undefined;
  };

  const save = async (event) => {
    event.preventDefault();
    const current = rules ? currentRules(rules) : { value: null, error: null };
    const found = [...(current.error ? [current.error] : []), ...(checkReason(reason) ? [checkReason(reason)] : [])];
    setErrors(found);
    if (found.length) return;
    setPending(true);
    try {
      const result = await updateProgrammeDraft(draft.draft_id, draft.version, reason, record, current.value);
      onSaved(result.draft, 'Draft saved');
    } catch (error) {
      const info = describeWriteError(error);
      setErrors([info.title, info.message, ...info.reasons]);
    } finally {
      setPending(false);
    }
  };

  return (
    <form onSubmit={save} className="space-y-6">
      <DraftRecordForm record={record} onChange={setRecord} reference={reference.template} programmes={reference.programmes} disabled={pending} />
      <section className="space-y-3">
        <h3 className="text-sm font-bold text-slate-900">Structured eligibility rules</h3>
        {!rules ? (
          <button type="button" className={secondaryButton} disabled={pending}
            onClick={() => setRules(startRulesState(emptyEligibility(new Date().toISOString().slice(0, 10))))}>Add rules</button>
        ) : (
          <>
            <RulesEditor state={rules} onChange={(next) => { setRules(next); setCheck(null); }} original={draft.eligibility}
              subjects={reference.subjects} intakeTokens={reference.template.intake_tokens} disabled={pending} />
            <button type="button" className={secondaryButton} disabled={pending} onClick={runCheck}>Check rules without saving</button>
            <CheckResult check={check} />
          </>
        )}
      </section>
      <ReasonField id="draft-edit-reason" value={reason} onChange={setReason} disabled={pending} />
      <ErrorList errors={errors} />
      <div className="flex justify-end gap-3">
        <button type="button" className={secondaryButton} disabled={pending} onClick={onCancel}>Cancel</button>
        <button type="submit" className={primaryButton} disabled={pending}>{pending ? 'Saving…' : 'Save draft'}</button>
      </div>
    </form>
  );
};

const AdminProgrammeDraftDetail = () => {
  const { draftId } = useParams();
  const validId = isValidProgramId(draftId);
  const [reload, setReload] = useState(0);
  const [loaded, setLoaded] = useState({ key: null, draft: null, error: null });
  const [reference, setReference] = useState(null);
  const [editing, setEditing] = useState(false);
  const [feedback, setFeedback] = useState(null);
  const [withdrawing, setWithdrawing] = useState(false);
  const [withdrawReason, setWithdrawReason] = useState('');
  const [publishing, setPublishing] = useState(false);
  const [publishReason, setPublishReason] = useState('');
  const [confirmId, setConfirmId] = useState('');
  const [confirmCode, setConfirmCode] = useState('');
  const [pending, setPending] = useState(false);
  const key = `${draftId}#${reload}`;

  useEffect(() => {
    if (!validId) return undefined;
    let active = true;
    fetchProgrammeDraft(draftId)
      .then((draft) => { if (active) setLoaded({ key, draft, error: null }); })
      .catch((error) => { if (active) setLoaded({ key, draft: null, error }); });
    return () => { active = false; };
  }, [draftId, key, validId]);

  useEffect(() => {
    let active = true;
    loadDraftReference().then((data) => { if (active) setReference(data); }).catch(() => {});
    return () => { active = false; };
  }, []);

  if (!validId) return <RequestErrorPanel error={NOT_FOUND} describe={describeProgrammeRequestError} backTo={ADMIN_DRAFTS_PATH} backLabel="Back to drafts" />;
  if (loaded.key !== key) return <LoadingBlock label="Loading draft…" />;
  if (loaded.error) {
    return <RequestErrorPanel error={loaded.error} describe={describeProgrammeRequestError} backTo={ADMIN_DRAFTS_PATH}
      backLabel="Back to drafts" onRetry={() => setReload((n) => n + 1)} />;
  }

  const draft = loaded.draft;
  const record = draft.record;
  const changeable = draft.writes_enabled && draft.draft_status === 'draft';

  const saved = (next, title) => {
    if (next) setLoaded({ key, draft: next, error: null });
    else setReload((n) => n + 1);
    setEditing(false);
    setFeedback({ tone: 'success', title, message: 'The change is recorded in the change history.' });
  };

  const withdraw = async () => {
    setPending(true);
    try {
      const result = await withdrawProgrammeDraft(draft.draft_id, draft.version, withdrawReason);
      saved(result.draft, 'Draft withdrawn');
    } catch (error) {
      setFeedback({ tone: 'error', ...describeWriteError(error) });
    } finally {
      setPending(false);
      setWithdrawing(false);
    }
  };

  const publish = async () => {
    setPending(true);
    try {
      const result = await publishProgrammeDraft(draft.draft_id, draft.version, publishReason, confirmId, confirmCode);
      saved(result.draft, 'Programme published');
    } catch (error) {
      setFeedback({ tone: 'error', ...describeWriteError(error) });
    } finally {
      setPending(false);
      setPublishing(false);
    }
  };
  const readiness = draft.publish_readiness;
  const confirmed = confirmId === draft.draft_id && confirmCode === record.programme_code && !checkReason(publishReason);

  return (
    <div className="space-y-6">
      <Link to={ADMIN_DRAFTS_PATH} className="text-sm font-semibold text-blue-700 hover:underline">← Back to drafts</Link>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="scroll-mt-20 text-xl font-bold text-slate-900">{record.title || '(untitled draft)'}</h2>
            <p className="mt-1 text-sm text-slate-600">{[record.level, record.programme_code, record.institute && `UniKL ${record.institute}`].filter(Boolean).join(' · ')}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {draft.draft_status === 'withdrawn' && <Badge>Withdrawn</Badge>}
            {draft.draft_status === 'published' && <Badge tone="success">Published</Badge>}
            {draft.draft_status === 'draft' && <Badge tone="info">Draft</Badge>}
            <RuleStateBadge state={draft.rules.state} missing={!draft.eligibility} />
          </div>
        </div>
        <p className="mt-2 text-xs text-slate-500">Created {formatDateTime(draft.created_at)} · updated {formatDateTime(draft.updated_at)}</p>
        <TechnicalDetails className="mt-3">
          <p>Programme ID (if published): <span className="font-mono">{draft.draft_id}</span></p>
          <p>Draft revision: {draft.revision}</p>
        </TechnicalDetails>
        {draft.draft_status === 'published' ? (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
            <p className="font-semibold">Published as an active programme.</p>
            {draft.published_program_id && (
              <Link to={`/admin/programmes/${draft.published_program_id}`} className="font-semibold text-emerald-800 underline">Open the programme</Link>
            )}
          </div>
        ) : readiness.allowed ? (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
            <p className="font-semibold">Ready to publish</p>
            <p>Every check passes. Publishing is confirmed below and recorded in the change history.</p>
          </div>
        ) : (
          <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
            <p className="font-semibold">Publishing is blocked</p>
            <ul className="mt-1 list-disc pl-5">{readiness.blockers.map((b) => <li key={b}>{b}</li>)}</ul>
          </div>
        )}
        {draft.validation_errors.length > 0 && (
          <div className="mt-3"><p className="text-sm font-semibold text-red-800">The draft needs changes:</p><ErrorList errors={draft.validation_errors} /></div>
        )}
      </section>

      {feedback && (
        <div role="status" className={`rounded-xl border p-4 text-sm ${feedback.tone === 'success' ? 'border-emerald-200 bg-emerald-50 text-emerald-900' : 'border-red-200 bg-red-50 text-red-900'}`}>
          <p className="font-semibold">{feedback.title}</p><p>{feedback.message}</p>
          {feedback.reasons?.length > 0 && <ul className="mt-1 list-disc pl-5">{feedback.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
        </div>
      )}

      {editing && reference ? (
        <Section id="draft-edit-title" title="Edit draft">
          <Editor key={draft.version} draft={draft} reference={reference} onSaved={saved} onCancel={() => setEditing(false)} />
        </Section>
      ) : (
        <>
          <Section id="draft-record-title" title="Programme record"
            actions={changeable && reference && <button type="button" className={secondaryButton} onClick={() => { setFeedback(null); setEditing(true); }}>Edit draft</button>}>
            <dl className="grid gap-4 md:grid-cols-2">
              <Field label="Campus">{record.campuses}</Field>
              <Field label="Intakes">{formatIntakes(record.application_intakes)}</Field>
              <Field label="Source">{`${record.source_document} (dated ${record.source_as_at})`}</Field>
              <Field label="Programme page">{record.link ? <ExternalLink href={record.link}>Open programme page</ExternalLink> : '—'}</Field>
              <Field label="Categories">{`${record.pathway_category} · ${record.major_category} · ${record.specialisation}`}</Field>
              <Field label="Current recommendation criteria">{`${record.min_spm_credits} credits; Mathematics: ${gradeRequirement(record.min_math_grade)}; Bahasa Melayu: ${gradeRequirement(record.min_bm_grade)}; English: ${gradeRequirement(record.min_bi_grade)}; science ${record.requires_science ? 'required' : 'not required'}`}</Field>
              <div className="md:col-span-2"><Field label="Short description">{record.short_description}</Field></div>
              <Field label="Alternative programmes">{(record.alternative_pathway_ids ?? []).map((id) => reference?.programmes.find((p) => p.program_id === id)?.title ?? id).join(', ') || '—'}</Field>
              <Field label="Preparation resources">{(record.preparatory_guideline ?? []).length}</Field>
            </dl>
          </Section>
          <Section id="draft-rules-title" title="Structured eligibility rules">
            {!draft.eligibility && (
              <p className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700">
                No eligibility rules have been added to this draft yet. Use <strong>Edit draft</strong> and then
                <strong> Add rules</strong>. Rules will be needed before the draft could ever be published.
              </p>
            )}
            {draft.eligibility && draft.rules.errors.length === 0 && <EligibilityView eligibility={draft.eligibility} subjects={reference?.subjects ?? []} />}
            {draft.rules.errors.length > 0 && <ErrorList errors={draft.rules.errors} />}
          </Section>
          {changeable && readiness.allowed && (
            <Section id="draft-publish-title" title="Publish programme"
              description="Publishing creates the programme now: it appears immediately in the student catalogue, recommendations, preparation plans and assessment questions. To take it away later, archive the programme.">
              <ReasonField id="draft-publish-reason" value={publishReason} onChange={setPublishReason} disabled={pending} />
              <div className="mt-3 grid gap-3 md:grid-cols-2">
                <label className="block text-sm font-medium text-slate-700" htmlFor="draft-publish-id">
                  Type the programme ID to confirm
                  <input id="draft-publish-id" value={confirmId} onChange={(e) => setConfirmId(e.target.value)} disabled={pending}
                    autoComplete="off" spellCheck={false} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm" />
                </label>
                <label className="block text-sm font-medium text-slate-700" htmlFor="draft-publish-code">
                  Type the programme code to confirm
                  <input id="draft-publish-code" value={confirmCode} onChange={(e) => setConfirmCode(e.target.value)} disabled={pending}
                    autoComplete="off" spellCheck={false} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm" />
                </label>
              </div>
              <button type="button" disabled={pending || !confirmed} onClick={() => setPublishing(true)}
                className="mt-3 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-bold text-white hover:bg-emerald-700 disabled:opacity-50 cursor-pointer">
                Publish programme
              </button>
            </Section>
          )}
          {changeable && (
            <Section id="draft-withdraw-title" title="Withdraw draft" description="A withdrawn draft is kept for the record and can no longer be edited; nothing is deleted.">
              <ReasonField id="draft-withdraw-reason" value={withdrawReason} onChange={setWithdrawReason} disabled={pending} />
              <button type="button" disabled={pending || Boolean(checkReason(withdrawReason))} onClick={() => setWithdrawing(true)}
                className="mt-3 rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-bold text-red-700 hover:bg-red-50 disabled:opacity-50 cursor-pointer">
                Withdraw draft
              </button>
            </Section>
          )}
        </>
      )}
      {publishing && (
        <ConfirmDialog title="Publish this programme?"
          message={`${record.title || draft.draft_id} (${record.programme_code}) will become an active programme immediately and be shown to students.`}
          confirmLabel="Publish" pendingLabel="Publishing…" pending={pending}
          onConfirm={publish} onCancel={() => setPublishing(false)} />
      )}
      {withdrawing && (
        <ConfirmDialog title="Withdraw this draft?" message={`${record.title || draft.draft_id} will be marked as withdrawn. It is not deleted.`}
          confirmLabel="Withdraw" pendingLabel="Withdrawing…" tone="danger" pending={pending}
          onConfirm={withdraw} onCancel={() => setWithdrawing(false)} />
      )}
    </div>
  );
};

export default AdminProgrammeDraftDetail;
