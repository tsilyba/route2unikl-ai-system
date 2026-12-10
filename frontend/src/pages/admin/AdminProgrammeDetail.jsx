// frontend/src/pages/admin/AdminProgrammeDetail.jsx
//
// Admin "Programme Details" (Admin Batch 1). Data: GET /api/admin/programs/{id} (require_admin), the reference data
// and the change history. Editable here, and only when the backend runs with the local Firebase emulators:
// programme details (descriptions, campuses, link), application intakes with their source, preparation resources,
// the structured eligibility rules (validated JSON), and archive / reactivate. Every change needs a reason, carries
// the version that was read (a concurrent change is refused) and is recorded in the change history.
// Read-only by design: title, level, categories, programme code and institute, alternative pathways and the legacy
// recommender criteria (changing them would make the live legacy and the structured recommendations disagree).
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import AdminIcon from '../../components/admin/AdminIcons';
import ConfirmDialog from '../../components/admin/ConfirmDialog';
import RulesEditor from '../../components/admin/RulesEditor';
import { currentRules, emptyEligibility, startRulesState } from '../../utils/eligibilityForm';
import {
  archiveProgramme,
  checkProgrammeEligibility,
  fetchAdminProgramme,
  fetchProgrammeAudit,
  fetchProgrammeReferenceData,
  reactivateProgramme,
  updateProgrammeDetails,
  updateProgrammeEligibility,
  updateProgrammeIntakes,
  updateProgrammeResources,
} from '../../utils/adminProgrammesApi';
import {
  AdminProgrammesRequestError,
  EMPTY_RESOURCE,
  MAX_REASON_LENGTH,
  MAX_RESOURCES,
  changedDetailFields,
  checkDetails,
  checkIntakes,
  checkReason,
  checkResources,
  describeProgrammeRequestError,
  describeWriteError,
  formatDateTime,
  getOperationLabel,
  getRuleStateHelp,
  getRuleStateLabel,
  isValidProgramId,
  orderIntakes,
  programmeDetailPath,
  subjectName,
  trimResources,
} from '../../utils/adminProgrammes';
import { LoadingBlock, RequestErrorPanel } from './AdminUsers';
import { Badge, RuleStateBadge, StatusBadge } from '../../components/admin/ProgrammeBadges';
import { ExternalLink, TechnicalDetails } from '../../components/admin/AdminUi';
import { formatIntake, formatIntakes, gradeRequirement, humanise } from '../../utils/adminLabels';

const NOT_FOUND = new AdminProgrammesRequestError(404, 'PROGRAM_NOT_FOUND');
const PROGRAMMES_PATH = '/admin/programmes';

const FEEDBACK_TONES = {
  success: 'border-emerald-200 bg-emerald-50 text-emerald-900',
  warning: 'border-amber-200 bg-amber-50 text-amber-900',
  info: 'border-blue-200 bg-blue-50 text-blue-900',
  error: 'border-red-200 bg-red-50 text-red-900',
};

const inputClasses =
  'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200 disabled:bg-slate-100';
const primaryButton =
  'inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-bold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 cursor-pointer';
const secondaryButton =
  'rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-blue-600 cursor-pointer';

// ------------------------------------------------------------------------------------------- building blocks
export const Section = ({ id, title, description, actions, children }) => (
  <section aria-labelledby={id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h2 id={id} className="text-base font-bold text-slate-900">{title}</h2>
        {description && <p className="mt-1 text-sm text-slate-600">{description}</p>}
      </div>
      {actions}
    </div>
    {children}
  </section>
);

export const Field = ({ label, children }) => (
  <div>
    <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</dt>
    <dd className="mt-1 whitespace-pre-line break-words text-sm text-slate-800">{children}</dd>
  </div>
);

export const ErrorList = ({ errors }) =>
  errors.length > 0 && (
    <ul role="alert" className="list-disc space-y-1 rounded-lg border border-red-200 bg-red-50 py-2 pl-8 pr-3 text-sm text-red-800">
      {errors.map((error) => <li key={error}>{error}</li>)}
    </ul>
  );

export const ReasonField = ({ id, value, onChange, disabled }) => (
  <div>
    <label htmlFor={id} className="block text-sm font-medium text-slate-700">Reason for this change (recorded in the change history)</label>
    <textarea id={id} rows={2} value={value} maxLength={MAX_REASON_LENGTH} disabled={disabled}
      onChange={(event) => onChange(event.target.value)} className={`mt-1 ${inputClasses}`}
      placeholder="For example: corrected the description from the official programme page" />
  </div>
);

const EditButton = ({ onClick, enabled, label = 'Edit' }) =>
  enabled ? (
    <button type="button" onClick={onClick} className={secondaryButton}>{label}</button>
  ) : null;

export const FormButtons = ({ pending, onCancel, saveLabel = 'Save changes' }) => (
  <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
    <button type="button" onClick={onCancel} disabled={pending} className={secondaryButton}>Cancel</button>
    <button type="submit" disabled={pending} className={primaryButton}>
      {pending && <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" aria-hidden="true" />}
      {pending ? 'Saving…' : saveLabel}
    </button>
  </div>
);

// Runs one guarded edit: client checks, then the save; returns true when saved.
const useEditor = (onSave) => {
  const [pending, setPending] = useState(false);
  const [errors, setErrors] = useState([]);
  const submit = async (checks, label, call) => {
    const found = checks.filter(Boolean).flat();
    setErrors(found);
    if (found.length) return false;
    setPending(true);
    try {
      return await onSave(label, call);
    } finally {
      setPending(false);
    }
  };
  return { pending, errors, setErrors, submit };
};

// ------------------------------------------------------------------------------------------- sections
const DetailsSection = ({ detail, writable, onSave }) => {
  const program = detail.program;
  const [form, setForm] = useState(null);
  const [reason, setReason] = useState('');
  const editor = useEditor(onSave);
  const start = () => {
    setForm({ short_description: program.short_description, knowledge_context: program.knowledge_context,
      campuses: program.campuses, link: program.link });
    setReason('');
    editor.setErrors([]);
  };

  const save = async (event) => {
    event.preventDefault();
    const changed = changedDetailFields(program, form);
    const nothing = Object.keys(changed).length === 0 ? ['Nothing has changed.'] : [];
    const ok = await editor.submit([checkDetails(form), nothing, checkReason(reason)], 'Programme details',
      (version) => updateProgrammeDetails(program.program_id, version, reason, changed));
    if (ok) setForm(null);
  };

  return (
    <Section id="details-title" title="Programme details"
      description="Saved to the programme record. Student pages and the AI assessment still use their own copy of the catalogue, so these changes are not yet visible to students."
      actions={!form && <EditButton onClick={start} enabled={writable} />}>
      {!form ? (
        <dl className="grid gap-4 md:grid-cols-2">
          <Field label="Short description">{program.short_description}</Field>
          <Field label="Campuses">{program.campuses}</Field>
          <div className="md:col-span-2"><Field label="Knowledge context">{program.knowledge_context}</Field></div>
          <Field label="Programme page"><ExternalLink href={program.link}>Open programme page</ExternalLink></Field>
        </dl>
      ) : (
        <form onSubmit={save} className="space-y-4">
          {[['short_description', 'Short description', 3], ['knowledge_context', 'Knowledge context', 6],
            ['campuses', 'Campuses', 1], ['link', 'Programme link (https)', 1]].map(([name, label, rows]) => (
            <div key={name}>
              <label htmlFor={`edit-${name}`} className="block text-sm font-medium text-slate-700">{label}</label>
              <textarea id={`edit-${name}`} rows={rows} value={form[name]} disabled={editor.pending}
                onChange={(event) => setForm({ ...form, [name]: event.target.value })} className={`mt-1 ${inputClasses}`} />
            </div>
          ))}
          <ReasonField id="details-reason" value={reason} onChange={setReason} disabled={editor.pending} />
          <ErrorList errors={editor.errors} />
          <FormButtons pending={editor.pending} onCancel={() => setForm(null)} />
        </form>
      )}
    </Section>
  );
};

const LegacyCriteriaSection = ({ program }) => (
  <Section id="legacy-title" title="Original minimum-grade criteria (read-only)"
    description="These simple minimum grades are no longer used for student recommendations: students' recommendations and preparation plans use the structured eligibility rules above. They are kept, unchanged and read-only, as part of the programme record."
    actions={<Badge>Read-only</Badge>}>
    <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <Field label="Minimum SPM credits">{program.min_spm_credits}</Field>
      <Field label="Mathematics">{gradeRequirement(program.min_math_grade)}</Field>
      <Field label="Bahasa Melayu">{gradeRequirement(program.min_bm_grade)}</Field>
      <Field label="English">{gradeRequirement(program.min_bi_grade)}</Field>
      <Field label="Science required">{program.requires_science ? 'Yes' : 'No'}</Field>
      <Field label="Categories">{`${program.pathway_category} · ${program.major_category} · ${program.specialisation}`}</Field>
      <div className="sm:col-span-2 lg:col-span-3"><Field label="Requirement text">{program.min_requirements_text}</Field></div>
    </dl>
  </Section>
);

const IntakesSection = ({ detail, writable, onSave }) => {
  const program = detail.program;
  const tokens = detail.intake_tokens;
  const [form, setForm] = useState(null);
  const [reason, setReason] = useState('');
  const editor = useEditor(onSave);
  const start = () => {
    setForm({ intakes: program.application_intakes ?? [], sourceDocument: program.source_document ?? '',
      sourceAsAt: program.source_as_at ?? '' });
    setReason('');
    editor.setErrors([]);
  };
  const toggle = (token) => setForm({
    ...form, intakes: form.intakes.includes(token) ? form.intakes.filter((t) => t !== token) : [...form.intakes, token],
  });

  const save = async (event) => {
    event.preventDefault();
    const value = { ...form, intakes: orderIntakes(form.intakes, tokens), sourceDocument: form.sourceDocument.trim() };
    const ok = await editor.submit(
      [checkIntakes({ ...value, active: program.status === 'active' }, tokens), checkReason(reason)],
      'Application intakes', (version) => updateProgrammeIntakes(program.program_id, version, reason, value));
    if (ok) setForm(null);
  };

  return (
    <Section id="intakes-title" title="Catalogue and application intakes"
      description="The intakes in which this programme accepts applications. Changing them requires citing the document they come from; the previous values stay in the change history."
      actions={!form && <EditButton onClick={start} enabled={writable} label="Edit intakes" />}>
      {detail.warnings.length > 0 && (
        <ul className="mb-4 space-y-1 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          {detail.warnings.map((warning) => <li key={warning}>{warning}</li>)}
        </ul>
      )}
      {!form ? (
        <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Programme code">{program.programme_code ?? '—'}</Field>
          <Field label="Institute">{program.institute ?? '—'}</Field>
          <Field label="Application intakes">{formatIntakes(program.application_intakes)}</Field>
          <div className="sm:col-span-2"><Field label="Source document">{program.source_document ?? '—'}</Field></div>
          <Field label="Source as at">{program.source_as_at ?? '—'}</Field>
        </dl>
      ) : (
        <form onSubmit={save} className="space-y-4">
          <fieldset>
            <legend className="text-sm font-medium text-slate-700">Application intakes</legend>
            <div className="mt-2 flex flex-wrap gap-4">
              {tokens.map((token) => (
                <label key={token} className="inline-flex items-center gap-2 text-sm text-slate-800">
                  <input type="checkbox" checked={form.intakes.includes(token)} disabled={editor.pending}
                    onChange={() => toggle(token)} className="h-4 w-4 rounded border-slate-300" />
                  {formatIntake(token)}
                </label>
              ))}
            </div>
          </fieldset>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label htmlFor="intake-source" className="block text-sm font-medium text-slate-700">Source document</label>
              <input id="intake-source" type="text" value={form.sourceDocument} maxLength={500} disabled={editor.pending}
                onChange={(event) => setForm({ ...form, sourceDocument: event.target.value })} className={`mt-1 ${inputClasses}`} />
            </div>
            <div>
              <label htmlFor="intake-as-at" className="block text-sm font-medium text-slate-700">Source as at</label>
              <input id="intake-as-at" type="date" value={form.sourceAsAt} disabled={editor.pending}
                onChange={(event) => setForm({ ...form, sourceAsAt: event.target.value })} className={`mt-1 ${inputClasses}`} />
            </div>
          </div>
          <ReasonField id="intakes-reason" value={reason} onChange={setReason} disabled={editor.pending} />
          <ErrorList errors={editor.errors} />
          <FormButtons pending={editor.pending} onCancel={() => setForm(null)} />
        </form>
      )}
    </Section>
  );
};

const ResourcesSection = ({ detail, writable, onSave }) => {
  const program = detail.program;
  const [rows, setRows] = useState(null);
  const [reason, setReason] = useState('');
  const editor = useEditor(onSave);
  const start = () => {
    setRows(program.preparatory_guideline.map((resource) => ({ ...resource })));
    setReason('');
    editor.setErrors([]);
  };
  const update = (index, name, value) => setRows(rows.map((row, i) => (i === index ? { ...row, [name]: value } : row)));
  const move = (index, step) => {
    const next = [...rows];
    [next[index], next[index + step]] = [next[index + step], next[index]];
    setRows(next);
  };

  const save = async (event) => {
    event.preventDefault();
    const ok = await editor.submit([checkResources(rows), checkReason(reason)], 'Preparation resources',
      (version) => updateProgrammeResources(program.program_id, version, reason, trimResources(rows)));
    if (ok) setRows(null);
  };

  return (
    <Section id="resources-title" title={`Preparation resources (${program.preparatory_guideline.length})`}
      description="Learning resources for the preparation plan. Students' preparation page still uses its own copy of the catalogue, so changes here are not yet visible to students."
      actions={!rows && <EditButton onClick={start} enabled={writable} label="Edit resources" />}>
      {!rows ? (
        program.preparatory_guideline.length === 0 ? (
          <p className="text-sm text-slate-600">No resources recorded.</p>
        ) : (
          <ol className="divide-y divide-slate-100">
            {program.preparatory_guideline.map((resource, index) => (
              <li key={`${resource.link}-${index}`} className="py-2 text-sm">
                <p className="font-semibold text-slate-900">{resource.title}</p>
                <p className="text-slate-600">{resource.subject} · {resource.platform}</p>
                <ExternalLink href={resource.link}>Open resource</ExternalLink>
              </li>
            ))}
          </ol>
        )
      ) : (
        <form onSubmit={save} className="space-y-4">
          {rows.map((row, index) => (
            <fieldset key={index} className="rounded-xl border border-slate-200 p-3">
              <legend className="px-1 text-sm font-semibold text-slate-700">Resource {index + 1}</legend>
              <div className="grid gap-3 md:grid-cols-2">
                {['title', 'platform', 'subject', 'link'].map((name) => (
                  <div key={name}>
                    <label htmlFor={`resource-${index}-${name}`} className="block text-xs font-medium capitalize text-slate-600">{name}</label>
                    <input id={`resource-${index}-${name}`} type={name === 'link' ? 'url' : 'text'} value={row[name]}
                      disabled={editor.pending} onChange={(event) => update(index, name, event.target.value)}
                      className={`mt-1 ${inputClasses}`} />
                  </div>
                ))}
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                <button type="button" onClick={() => move(index, -1)} disabled={editor.pending || index === 0} className={secondaryButton}>Move up</button>
                <button type="button" onClick={() => move(index, 1)} disabled={editor.pending || index === rows.length - 1} className={secondaryButton}>Move down</button>
                <button type="button" onClick={() => setRows(rows.filter((_, i) => i !== index))} disabled={editor.pending}
                  className="rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-semibold text-red-700 transition hover:bg-red-50 disabled:opacity-50 cursor-pointer">
                  Remove
                </button>
              </div>
            </fieldset>
          ))}
          <button type="button" onClick={() => setRows([...rows, { ...EMPTY_RESOURCE }])}
            disabled={editor.pending || rows.length >= MAX_RESOURCES} className={secondaryButton}>
            Add resource
          </button>
          <ReasonField id="resources-reason" value={reason} onChange={setReason} disabled={editor.pending} />
          <ErrorList errors={editor.errors} />
          <FormButtons pending={editor.pending} onCancel={() => setRows(null)} />
        </form>
      )}
    </Section>
  );
};

// --- structured eligibility (readable view)
const subjectList = (group, subjects) =>
  group.subjects.includes('*') ? 'any subjects' : group.subjects.map((id) => subjectName(subjects, id)).join(', ');

const Group = ({ group, subjects }) => (
  <div className="rounded-lg bg-slate-50 p-2 text-sm text-slate-800">
    {group.label && <span className="font-semibold">{group.label}: </span>}
    {group.count === 1 && !group.subjects.includes('*') && group.subjects.length === 1
      ? subjectList(group, subjects)
      : `${group.count} of ${subjectList(group, subjects)}`}
    {' — '}{gradeRequirement(group.min_grade)}
    {group.exclusive && <span className="text-slate-500"> (each subject counted once)</span>}
    {group.substitutions?.map((s) => (
      <span key={`${s.subject_id}-${s.replaces}`} className="block text-xs text-slate-600">
        {subjectName(subjects, s.subject_id)} may replace {subjectName(subjects, s.replaces)}
      </span>
    ))}
    {group.published_references?.map((r) => (
      <span key={r.text} className="block text-xs text-amber-700">As published (not yet mapped to a subject): {r.text}</span>
    ))}
  </div>
);

const Pathway = ({ pathway, index, subjects, open }) => (
  <li className="rounded-xl border border-slate-200">
    <details open={open} className="group">
      <summary className="flex cursor-pointer list-none items-start justify-between gap-2 p-3 text-sm font-semibold text-slate-900">
        <span className="min-w-0">Academic pathway {index + 1}: {pathway.label}</span>
        <span className="shrink-0 text-xs font-normal text-blue-700 group-open:hidden">Show</span>
        <span className="hidden shrink-0 text-xs font-normal text-blue-700 group-open:inline">Hide</span>
      </summary>
      <div className="space-y-2 px-3 pb-3">
        {pathway.min_credits && <p className="text-sm text-slate-700">At least {pathway.min_credits} SPM credits (C or above)</p>}
        {pathway.min_at_grade?.map((entry) => (
          <p key={entry.min_grade} className="text-sm text-slate-700">At least {entry.count} subjects — {gradeRequirement(entry.min_grade)}</p>
        ))}
        {pathway.requirements.map((item) =>
          item.any_of ? (
            <div key={item.id} className="space-y-1">
              <p className="text-sm font-semibold text-slate-700">{item.label ?? 'One of these subject sets'}:</p>
              {item.any_of.map((alternative, i) => (
                <div key={i} className="ml-3 space-y-1 border-l-2 border-slate-200 pl-3">
                  {alternative.map((group) => <Group key={group.id} group={group} subjects={subjects} />)}
                </div>
              ))}
            </div>
          ) : (
            <Group key={item.id} group={item} subjects={subjects} />
          ))}
        {pathway.conditions.map((condition) => (
          <p key={condition.id} className="text-sm text-amber-800">Also required ({humanise(condition.kind)}): {condition.text}</p>
        ))}
        {pathway.bridging && <p className="text-sm text-amber-800">Bridging: {pathway.bridging.text}</p>}
        {pathway.notes && <p className="text-xs text-slate-500">{pathway.notes}</p>}
        <TechnicalDetails summary="References">
          <p>Pathway ID: <span className="font-mono">{pathway.id}</span></p>
          <p>Cited sources: {[...(pathway.source_ids ?? []), ...(pathway.interpretation_ids ?? [])].join(', ') || '—'}</p>
        </TechnicalDetails>
      </div>
    </details>
  </li>
);

export const EligibilityView = ({ eligibility, subjects }) => (
  <div className="space-y-4">
    <dl className="grid gap-4 sm:grid-cols-2">
      <Field label="Verification">{humanise(eligibility.verification.status)}{eligibility.verification.notes ? ` — ${eligibility.verification.notes}` : ''}</Field>
      <Field label="Confirmed for these intakes?">
        {eligibility.applicability.status === 'confirmed' ? 'Confirmed' : 'Not confirmed'}
        {eligibility.applicability.intakes?.length ? ` (${formatIntakes(eligibility.applicability.intakes)})` : ''}
      </Field>
    </dl>
    <div>
      <h3 className="text-sm font-bold text-slate-900">Academic pathways (meeting any one pathway is enough)</h3>
      {eligibility.pathways.length === 0 ? <p className="text-sm text-slate-600">No SPM pathway is recorded.</p> : (
        <ol className="mt-2 space-y-2">
          {eligibility.pathways.map((p, i) => (
            <Pathway key={p.id} pathway={p} index={i} subjects={subjects} open={eligibility.pathways.length <= 2} />
          ))}
        </ol>
      )}
    </div>
    {eligibility.unresolved?.length > 0 && (
      <div>
        <h3 className="text-sm font-bold text-amber-800">Still to be resolved</h3>
        <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-amber-900">
          {eligibility.unresolved.map((u) => <li key={u.id}>{humanise(u.kind)}: {u.text}</li>)}
        </ul>
      </div>
    )}
    {eligibility.other_routes?.length > 0 && (
      <div>
        <h3 className="text-sm font-bold text-slate-900">Other qualifications (recorded for information; not assessed)</h3>
        <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
          {eligibility.other_routes.map((r) => <li key={r.id}>{humanise(r.qualification)}: {r.text}</li>)}
        </ul>
      </div>
    )}
    <div>
      <h3 className="text-sm font-bold text-slate-900">Sources (kept permanently)</h3>
      <ul className="mt-1 space-y-2 text-sm text-slate-700">
        {eligibility.sources.map((s) => (
          <li key={s.id}>
            <span className="font-medium">{s.title}</span>
            <span className="text-slate-500"> · {humanise(s.kind)}{s.as_at ? ` · as at ${s.as_at}` : ''}{s.accessed ? ` · accessed ${s.accessed}` : ''}</span>
            {s.notes && <span className="block text-xs text-slate-500">{s.notes}</span>}
            {s.url && <ExternalLink href={s.url} className="text-xs">Open source</ExternalLink>}
          </li>
        ))}
        {(eligibility.interpretations ?? []).map((i) => (
          <li key={i.id}><span className="font-medium">Owner decision</span><span className="text-slate-500"> · approved {i.approved_on}</span>
            <span className="block">{i.text}</span></li>
        ))}
      </ul>
    </div>
    <TechnicalDetails>
      <p>Schema version {eligibility.schema_version}, revision {eligibility.revision}</p>
      <p>Scope: {eligibility.scope.qualification} from {eligibility.scope.from_exam_year}</p>
      <p>Shared policy: {eligibility.general_policy?.id ?? '—'} version {eligibility.general_policy?.version ?? '—'}</p>
      <p>Source IDs: {eligibility.sources.map((x) => x.id).join(', ')}</p>
      {(eligibility.interpretations ?? []).length > 0 && <p>Decision IDs: {eligibility.interpretations.map((x) => x.id).join(', ')}</p>}
    </TechnicalDetails>
  </div>
);

// Shared check result and acknowledgement controls (programmes and drafts).
export const CheckResult = ({ check }) => {
  if (!check) return null;
  const extra = [...(check.code === 'NO_CHANGES' ? ['Nothing has changed.'] : []),
    ...(check.code === 'PROGRAM_CHANGED' ? ['The rules were changed meanwhile: reload the page.'] : [])];
  return (
    <div className="space-y-2">
      <p role="status" className={`text-sm font-semibold ${check.valid ? 'text-emerald-700' : 'text-red-700'}`}>
        {check.valid
          ? `Valid: ${getRuleStateLabel(check.rule_state_before)} → ${getRuleStateLabel(check.rule_state_after)}, revision ${check.revision_after}`
          : 'Not accepted'}
      </p>
      {!check.valid && <ErrorList errors={[...check.errors, ...check.blocked_reasons, ...extra]} />}
    </div>
  );
};

const EligibilitySection = ({ detail, writable, subjects, onSave }) => {
  const program = detail.program;
  const rules = detail.rules;
  const [state, setState] = useState(null);
  const [reason, setReason] = useState('');
  const [acknowledge, setAcknowledge] = useState(false);
  const [check, setCheck] = useState(null);
  const [checking, setChecking] = useState(false);
  const editor = useEditor(onSave);
  const viewable = detail.eligibility && rules.errors.length === 0;

  const start = () => {
    const initial = detail.eligibility ?? emptyEligibility(new Date().toISOString().slice(0, 10));
    // Stored rules that do not pass validation open in the advanced editor (the form needs a valid structure).
    const fresh = startRulesState(initial);
    setState(viewable || !detail.eligibility ? fresh : { ...fresh, mode: 'json' });
    setReason('');
    setAcknowledge(false);
    setCheck(null);
    editor.setErrors([]);
  };

  const change = (next) => {
    setState(next);
    setCheck(null);
  };

  const runCheck = async () => {
    const current = currentRules(state);
    if (current.error) {
      editor.setErrors([current.error]);
      return;
    }
    editor.setErrors([]);
    setChecking(true);
    try {
      setCheck(await checkProgrammeEligibility(program.program_id, current.value, acknowledge));
    } catch (error) {
      const info = describeWriteError(error);
      editor.setErrors([info.title, ...info.reasons]);
    } finally {
      setChecking(false);
    }
  };

  const save = async (event) => {
    event.preventDefault();
    const current = currentRules(state);
    const ok = await editor.submit([current.error ? [current.error] : [], checkReason(reason)], 'Structured eligibility',
      (version) => updateProgrammeEligibility(program.program_id, version, reason, current.value, acknowledge));
    if (ok) setState(null);
  };

  return (
    <Section id="eligibility-title" title="Structured eligibility rules"
      description="Detailed entry requirements used for students' recommendations and preparation plans (on the local development setup, where recommendations are switched on). Changes apply to the next recommendation a student requests."
      actions={!state && <EditButton onClick={start} enabled={writable} label="Edit rules" />}>
      <div className="mb-4 flex flex-wrap items-center gap-2 text-sm">
        <RuleStateBadge state={rules.state} missing={rules.reason === 'missing'} />
        {rules.revision && <Badge>Revision {rules.revision}</Badge>}
        <span className="text-slate-600">{rules.reason === 'missing' ? 'No structured eligibility rules have been added to this programme yet.' : getRuleStateHelp(rules.state)}</span>
      </div>
      {rules.errors.length > 0 && (
        <div className="mb-4">
          <p className="text-sm font-semibold text-red-800">The stored rules are not valid:</p>
          <ErrorList errors={rules.errors} />
        </div>
      )}
      {!state && !detail.eligibility && <p className="text-sm text-slate-600">No structured eligibility object is stored for this programme.</p>}
      {!state && viewable && <EligibilityView eligibility={detail.eligibility} subjects={subjects} />}
      {state && (
        <form onSubmit={save} className="space-y-4">
          <RulesEditor state={state} onChange={change} original={detail.eligibility} subjects={subjects}
            intakeTokens={detail.intake_tokens} disabled={editor.pending} />
          <label className="flex items-start gap-2 text-sm text-slate-800">
            <input type="checkbox" checked={acknowledge} disabled={editor.pending} className="mt-0.5 h-4 w-4"
              onChange={(event) => {
                setAcknowledge(event.target.checked);
                setCheck(null);
              }} />
            I confirm that a change allowing a positive (provisional) recommendation claim is intended and supported by the cited sources.
          </label>
          <button type="button" onClick={runCheck} disabled={checking || editor.pending} className={secondaryButton}>
            {checking ? 'Checking…' : 'Check without saving'}
          </button>
          <CheckResult check={check} />
          <ReasonField id="eligibility-reason" value={reason} onChange={setReason} disabled={editor.pending} />
          <ErrorList errors={editor.errors} />
          <FormButtons pending={editor.pending} onCancel={() => setState(null)} saveLabel="Save rules" />
        </form>
      )}
    </Section>
  );
};

const RelationshipsSection = ({ detail }) => {
  const Item = ({ item }) => (
    <li className="flex flex-wrap items-center gap-2 py-1 text-sm">
      {item.status === 'missing' ? (
        <span className="font-mono text-xs text-red-700">{item.program_id} (missing)</span>
      ) : (
        <Link to={programmeDetailPath(item.program_id)} className="text-blue-700 hover:underline">{item.title}</Link>
      )}
      {item.status !== 'missing' && <StatusBadge status={item.status} />}
    </li>
  );
  return (
    <Section id="relationships-title" title="Alternative pathways (read-only)"
      description="Programme-to-programme references; editing them is planned for a later batch.">
      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <h3 className="text-sm font-bold text-slate-900">This programme suggests</h3>
          {detail.alternatives.length ? <ul>{detail.alternatives.map((a) => <Item key={a.program_id} item={a} />)}</ul>
            : <p className="text-sm text-slate-600">None.</p>}
        </div>
        <div>
          <h3 className="text-sm font-bold text-slate-900">Suggested by</h3>
          {detail.referenced_by.length ? <ul>{detail.referenced_by.map((a) => <Item key={a.program_id} item={a} />)}</ul>
            : <p className="text-sm text-slate-600">None.</p>}
        </div>
      </div>
    </Section>
  );
};

const StatusSection = ({ detail, writable, onSave }) => {
  const program = detail.program;
  const archiving = program.status === 'active';
  const action = archiving ? detail.actions.archive : detail.actions.reactivate;
  const [reason, setReason] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);
  const activeReferrers = detail.referenced_by.filter((p) => p.status === 'active');

  const open = () => {
    const problem = checkReason(reason);
    setError(problem);
    if (!problem) setConfirming(true);
  };
  const confirm = async () => {
    setPending(true);
    const call = archiving ? archiveProgramme : reactivateProgramme;
    const ok = await onSave(archiving ? 'Archive' : 'Reactivation', (version) => call(program.program_id, version, reason));
    setPending(false);
    setConfirming(false);
    if (ok) setReason('');
  };

  return (
    <Section id="status-title" title="Programme status"
      description="Archived programmes are hidden from students and both recommenders, and are never deleted.">
      <div className="flex flex-wrap items-center gap-2 text-sm">Current status: <StatusBadge status={program.status} /></div>
      {!action.allowed && (
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-700">
          {action.reasons.map((r) => <li key={r}>{r}</li>)}
        </ul>
      )}
      {writable && action.allowed && (
        <div className="mt-4 space-y-3">
          {archiving && activeReferrers.length > 0 && (
            <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              {activeReferrers.length} active programme{activeReferrers.length === 1 ? ' suggests' : 's suggest'} this programme as an alternative pathway; those references will point to an archived programme.
            </p>
          )}
          <ReasonField id="status-reason" value={reason} onChange={setReason} disabled={pending} />
          {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
          <button type="button" onClick={open} disabled={pending}
            className={archiving ? 'rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-bold text-red-700 transition hover:bg-red-50 disabled:opacity-50 cursor-pointer' : primaryButton}>
            {archiving ? 'Archive programme' : 'Reactivate programme'}
          </button>
        </div>
      )}
      {confirming && (
        <ConfirmDialog
          title={archiving ? 'Archive this programme?' : 'Reactivate this programme?'}
          message={archiving
            ? `${program.title} will be hidden from students and from recommendations. It is not deleted and can be reactivated later.`
            : `${program.title} will be shown to students again and included in recommendations.`}
          confirmLabel={archiving ? 'Archive' : 'Reactivate'}
          pendingLabel={archiving ? 'Archiving…' : 'Reactivating…'}
          tone={archiving ? 'danger' : 'primary'}
          pending={pending}
          onConfirm={confirm}
          onCancel={() => setConfirming(false)}
        />
      )}
    </Section>
  );
};

const HistorySection = ({ programId, reloadKey }) => {
  const [state, setState] = useState({ key: null, entries: [], error: null });
  const key = `${programId}#${reloadKey}`;
  useEffect(() => {
    let active = true;
    fetchProgrammeAudit(programId)
      .then((data) => {
        if (active) setState({ key, entries: data.entries ?? [], error: null });
      })
      .catch((error) => {
        if (active) setState({ key, entries: [], error });
      });
    return () => {
      active = false;
    };
  }, [programId, key]);

  return (
    <Section id="history-title" title="Change history" description="Changes made through this page, newest first.">
      {state.key !== key && <p className="text-sm text-slate-600">Loading…</p>}
      {state.key === key && state.error && <p role="alert" className="text-sm text-red-700">The change history could not be loaded.</p>}
      {state.key === key && !state.error && state.entries.length === 0 && <p className="text-sm text-slate-600">No changes recorded.</p>}
      {state.key === key && state.entries.length > 0 && (
        <ol className="divide-y divide-slate-100">
          {state.entries.map((entry) => (
            <li key={entry.operation_id} className="py-2 text-sm">
              <p className="font-semibold text-slate-900">{getOperationLabel(entry.operation)}
                <span className="font-normal text-slate-500"> · {formatDateTime(entry.recorded_at)}</span></p>
              <p className="text-slate-700">{entry.reason}</p>
              <p className="text-xs text-slate-500">
                Fields: {entry.changed_fields.join(', ') || '—'}
                {entry.rule_state_before !== entry.rule_state_after && ` · rules ${getRuleStateLabel(entry.rule_state_before)} → ${getRuleStateLabel(entry.rule_state_after)}`}
                {' · '}{entry.by_you ? 'by you' : 'by another administrator'}
              </p>
            </li>
          ))}
        </ol>
      )}
    </Section>
  );
};

// ------------------------------------------------------------------------------------------- page
const AdminProgrammeDetail = () => {
  const { programId } = useParams();
  const validId = isValidProgramId(programId);
  const [reload, setReload] = useState(0);
  const [loaded, setLoaded] = useState({ key: null, detail: null, error: null });
  const [subjects, setSubjects] = useState([]);
  const [feedback, setFeedback] = useState(null);
  const [historyKey, setHistoryKey] = useState(0);
  const key = `${programId}#${reload}`;

  useEffect(() => {
    if (!validId) return undefined;
    let active = true;
    fetchAdminProgramme(programId)
      .then((detail) => {
        if (active) setLoaded({ key, detail, error: null });
      })
      .catch((error) => {
        if (active) setLoaded({ key, detail: null, error });
      });
    return () => {
      active = false;
    };
  }, [programId, key, validId]);

  useEffect(() => {
    let active = true;
    fetchProgrammeReferenceData()
      .then((data) => {
        if (active) setSubjects(data.subjects ?? []);
      })
      .catch(() => {}); // subject names are a display aid; IDs are shown without them
    return () => {
      active = false;
    };
  }, []);

  const onSave = async (label, call) => {
    setFeedback(null);
    try {
      const result = await call(loaded.detail.version);
      if (result.program) setLoaded({ key, detail: result.program, error: null });
      else setReload((n) => n + 1);
      setHistoryKey((n) => n + 1);
      setFeedback({ tone: 'success', title: `${label} saved`, message: 'The change is recorded in the change history.', reasons: [] });
      return true;
    } catch (error) {
      setFeedback(describeWriteError(error));
      return false;
    }
  };

  if (!validId) return <RequestErrorPanel error={NOT_FOUND} describe={describeProgrammeRequestError} backTo={PROGRAMMES_PATH} backLabel="Back to programmes" />;
  if (loaded.key !== key) return <LoadingBlock label="Loading programme…" />;
  if (loaded.error) {
    return <RequestErrorPanel error={loaded.error} describe={describeProgrammeRequestError} backTo={PROGRAMMES_PATH}
      backLabel="Back to programmes" onRetry={() => setReload((n) => n + 1)} />;
  }

  const detail = loaded.detail;
  const program = detail.program;
  const writable = detail.writes_enabled;

  return (
    <div className="space-y-6">
      <Link to={PROGRAMMES_PATH} className="inline-flex items-center gap-1 text-sm font-semibold text-blue-700 hover:underline">
        ← Back to programmes
      </Link>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm" aria-labelledby="programme-title">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 id="programme-title" className="scroll-mt-20 text-xl font-bold text-slate-900">{program.title}</h2>
            <p className="mt-1 text-sm text-slate-600">
              {program.level}{program.programme_code ? ` · ${program.programme_code}` : ''}{program.institute ? ` · UniKL ${program.institute}` : ''}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <StatusBadge status={program.status} />
            <RuleStateBadge state={detail.rules.state} missing={detail.rules.reason === 'missing'} />
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Last changed here: {formatDateTime(detail.updated_at)} (see the change history for details)
        </p>
        <TechnicalDetails className="mt-3">
          <p>Programme ID: <span className="font-mono">{program.program_id}</span></p>
          <p>Record version: <span className="font-mono">{detail.version}</span></p>
          {detail.rules.revision && <p>Eligibility rules revision: {detail.rules.revision}</p>}
        </TechnicalDetails>
        {!writable && (
          <p className="mt-3 flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700">
            <AdminIcon name="lock" className="h-4 w-4" />
            Read-only: programme changes are available only when the backend runs with the local Firebase emulators.
          </p>
        )}
      </section>

      {feedback && (
        <div role={feedback.tone === 'error' ? 'alert' : 'status'} className={`rounded-xl border p-4 text-sm ${FEEDBACK_TONES[feedback.tone] ?? FEEDBACK_TONES.info}`}>
          <p className="font-semibold">{feedback.title}</p>
          <p className="mt-1">{feedback.message}</p>
          {feedback.reasons?.length > 0 && (
            <ul className="mt-2 list-disc space-y-1 pl-5">{feedback.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          )}
          {feedback.reload && (
            <button type="button" onClick={() => { setFeedback(null); setReload((n) => n + 1); setHistoryKey((n) => n + 1); }}
              className={`mt-3 ${secondaryButton}`}>
              Reload programme
            </button>
          )}
        </div>
      )}

      {/* key: editors restart from the stored values after every reload or save */}
      <div key={detail.version} className="space-y-6">
        <DetailsSection detail={detail} writable={writable} onSave={onSave} />
        <IntakesSection detail={detail} writable={writable} onSave={onSave} />
        <EligibilitySection detail={detail} writable={writable} subjects={subjects} onSave={onSave} />
        <ResourcesSection detail={detail} writable={writable} onSave={onSave} />
        <LegacyCriteriaSection program={program} />
        <RelationshipsSection detail={detail} />
        <StatusSection detail={detail} writable={writable} onSave={onSave} />
      </div>
      <HistorySection programId={program.program_id} reloadKey={historyKey} />
    </div>
  );
};

export default AdminProgrammeDetail;
