// frontend/src/components/admin/EligibilityFormEditor.jsx
//
// Form-based editor for a structured eligibility object, schema version 1 (Admin Batch 2). Used on Programme Details
// and Draft Details; the raw JSON editor remains as the explicitly labelled advanced option.
//
// Editable: verification status (never "verified") and notes, applicability intakes and notes, notes; pathways
// (label, minimum credits, minimum grades, citations, notes), subject groups (subjects from the canonical catalogue,
// minimum grade, count, distinct subjects, substitutions, citations), conditions, bridging, unresolved items, other
// (non-SPM) routes; new sources and owner interpretations.
// Read-only and preserved exactly: any-of alternatives (Firestore cannot store them), published references, scope,
// general policy, and the sources and interpretations that existed when editing started (provenance).
// The server validates every check and save; this form never decides validity on its own.
import { useId, useState } from 'react';
import {
  CONDITION_KINDS,
  EDITABLE_VERIFICATION,
  LIMITS,
  MIN_GRADES,
  OTHER_ROUTE_QUALIFICATIONS,
  SOURCE_KINDS,
  UNRESOLVED_KINDS,
  WILDCARD,
  duplicatePathway,
  edit,
  isAnyOf,
  lockedIds,
  newCondition,
  newGroup,
  newInterpretation,
  newOtherRoute,
  newPathway,
  newSource,
  newUnresolved,
  setCitations,
  setOptionalCount,
  setOptionalText,
  toggleSubject,
  unsupportedParts,
} from '../../utils/eligibilityForm';
import { subjectName } from '../../utils/adminProgrammes';
import { formatIntake, gradeRequirement, humanise } from '../../utils/adminLabels';

const keep = (value) => value;

const input = 'w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200 disabled:bg-slate-100';
const smallButton = 'rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer';
const dangerButton = 'rounded-lg border border-red-300 bg-white px-2.5 py-1 text-xs font-semibold text-red-700 transition hover:bg-red-50 disabled:opacity-50 cursor-pointer';
const today = () => new Date().toISOString().slice(0, 10);

const Labelled = ({ label, children, className = '' }) => {
  const id = useId();
  return (
    <div className={className}>
      <label htmlFor={id} className="block text-xs font-medium text-slate-600">{label}</label>
      <div className="mt-1">{typeof children === 'function' ? children(id) : children}</div>
    </div>
  );
};

const TextField = ({ label, value, onChange, disabled, multiline = false, className }) => (
  <Labelled label={label} className={className}>
    {(id) => (multiline
      ? <textarea id={id} rows={2} value={value ?? ''} disabled={disabled} onChange={(e) => onChange(e.target.value)} className={input} />
      : <input id={id} type="text" value={value ?? ''} disabled={disabled} onChange={(e) => onChange(e.target.value)} className={input} />)}
  </Labelled>
);

// `format` changes only the visible option text; the stored value is the option itself.
const SelectField = ({ label, value, options, onChange, disabled, className, format = humanise }) => (
  <Labelled label={label} className={className}>
    {(id) => (
      <select id={id} value={value ?? ''} disabled={disabled} onChange={(e) => onChange(e.target.value)} className={input}>
        {options.map((option) => <option key={option} value={option}>{format(option)}</option>)}
      </select>
    )}
  </Labelled>
);

const NumberField = ({ label, value, onChange, disabled, min = 1, max = 20, placeholder, className }) => (
  <Labelled label={label} className={className}>
    {(id) => (
      <input id={id} type="number" min={min} max={max} value={value ?? ''} placeholder={placeholder} disabled={disabled}
        onChange={(e) => onChange(e.target.value)} className={input} />
    )}
  </Labelled>
);

// Source and owner-interpretation citations of one element.
const Citations = ({ object, eligibility, disabled, onChange, required = false, sourcesOnly = false }) => (
  <fieldset className="text-xs">
    <legend className="font-medium text-slate-600">Cited sources{required ? ' (at least one)' : ''}</legend>
    <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1">
      {(eligibility.sources ?? []).map((source) => (
        <label key={source.id} className="inline-flex items-center gap-1">
          <input type="checkbox" disabled={disabled} checked={(object.source_ids ?? []).includes(source.id)}
            onChange={() => onChange({ sourceIds: toggle(object.source_ids ?? [], source.id) })} />
          <span className="font-mono">{source.id}</span>
        </label>
      ))}
      {!sourcesOnly && (eligibility.interpretations ?? []).map((entry) => (
        <label key={entry.id} className="inline-flex items-center gap-1">
          <input type="checkbox" disabled={disabled} checked={(object.interpretation_ids ?? []).includes(entry.id)}
            onChange={() => onChange({ interpretationIds: toggle(object.interpretation_ids ?? [], entry.id) })} />
          <span className="font-mono">{entry.id}</span>
        </label>
      ))}
    </div>
  </fieldset>
);

const toggle = (list, value) => (list.includes(value) ? list.filter((v) => v !== value) : [...list, value]);

const SubjectPicker = ({ group, subjects, disabled, onToggle }) => {
  const [query, setQuery] = useState('');
  const needle = query.trim().toLowerCase();
  const wildcard = group.subjects.includes(WILDCARD);
  const matches = needle
    ? subjects.filter((s) => s.name.toLowerCase().includes(needle) || s.id.toLowerCase().includes(needle)).slice(0, 12)
    : [];
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-1.5">
        {group.subjects.length === 0 && <span className="text-xs text-red-700">No subject selected yet.</span>}
        {group.subjects.map((id) => (
          <button key={id} type="button" disabled={disabled} onClick={() => onToggle(id)} title="Remove"
            className="rounded-full bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-800 ring-1 ring-blue-200 hover:bg-blue-100 cursor-pointer">
            {subjectName(subjects, id)} ×
          </button>
        ))}
      </div>
      <label className="inline-flex items-center gap-1 text-xs text-slate-700">
        <input type="checkbox" checked={wildcard} disabled={disabled} onChange={() => onToggle(WILDCARD)} />
        Any recognised subject (wildcard)
      </label>
      {!wildcard && (
        <div>
          <input type="search" value={query} disabled={disabled} onChange={(e) => setQuery(e.target.value)}
            placeholder="Search the SPM subject catalogue" aria-label="Search subjects" className={input} />
          {matches.length > 0 && (
            <ul className="mt-1 max-h-40 overflow-y-auto rounded-lg border border-slate-200 bg-white text-xs">
              {matches.map((s) => (
                <li key={s.id}>
                  <button type="button" disabled={disabled} onClick={() => { onToggle(s.id); setQuery(''); }}
                    className="flex w-full justify-between px-2 py-1 text-left hover:bg-slate-50 cursor-pointer">
                    <span>{s.name}</span>
                    <span className="font-mono text-slate-500">{group.subjects.includes(s.id) ? 'selected' : s.id}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
};

const GroupEditor = ({ group, eligibility, subjects, disabled, onChange, onRemove }) => {
  const update = (mutate) => onChange(edit(group, mutate));
  const listed = group.subjects.filter((id) => id !== WILDCARD);
  return (
    <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-semibold text-slate-700">Subject group <span className="font-mono">{group.id}</span></p>
        <button type="button" onClick={onRemove} disabled={disabled} className={dangerButton}>Remove group</button>
      </div>
      <div className="grid gap-3 sm:grid-cols-4">
        <TextField label="Label (optional)" value={group.label} disabled={disabled} className="sm:col-span-2"
          onChange={(v) => update((g) => setOptionalText(g, 'label', v))} />
        <NumberField label="How many subjects" value={group.count} disabled={disabled}
          onChange={(v) => update((g) => { g.count = v === '' ? '' : Number(v); })} />
        <SelectField label="Minimum grade" value={group.min_grade} options={MIN_GRADES} format={gradeRequirement} disabled={disabled}
          onChange={(v) => update((g) => { g.min_grade = v; })} />
      </div>
      <SubjectPicker group={group} subjects={subjects} disabled={disabled} onToggle={(id) => update((g) => toggleSubject(g, id))} />
      <label className="inline-flex items-center gap-1 text-xs text-slate-700">
        <input type="checkbox" checked={group.exclusive} disabled={disabled}
          onChange={(e) => update((g) => { g.exclusive = e.target.checked; })} />
        Needs distinct subjects (a subject used here cannot fill another distinct-subject group)
      </label>
      {listed.length >= 2 && (
        <div className="space-y-2">
          <p className="text-xs font-medium text-slate-600">Substitutions (one listed subject may replace another)</p>
          {(group.substitutions ?? []).map((sub, index) => (
            <div key={`${sub.subject_id}-${sub.replaces}-${index}`} className="grid gap-2 rounded border border-slate-200 bg-white p-2 sm:grid-cols-3">
              <SelectField label="Subject" value={sub.subject_id} options={listed} format={(id) => subjectName(subjects, id)} disabled={disabled}
                onChange={(v) => update((g) => { g.substitutions[index].subject_id = v; })} />
              <SelectField label="Replaces" value={sub.replaces} options={listed} format={(id) => subjectName(subjects, id)} disabled={disabled}
                onChange={(v) => update((g) => { g.substitutions[index].replaces = v; })} />
              <div className="flex items-end">
                <button type="button" disabled={disabled} className={dangerButton} onClick={() => update((g) => {
                  g.substitutions.splice(index, 1);
                  if (!g.substitutions.length) delete g.substitutions;
                })}>Remove</button>
              </div>
              <div className="sm:col-span-3">
                <Citations object={sub} eligibility={eligibility} disabled={disabled} required
                  onChange={(c) => update((g) => setCitations(g.substitutions[index], c))} />
              </div>
            </div>
          ))}
          {(group.substitutions?.length ?? 0) < LIMITS.substitutions && (
            <button type="button" disabled={disabled} className={smallButton} onClick={() => update((g) => {
              g.substitutions = [...(g.substitutions ?? []), { subject_id: listed[1], replaces: listed[0],
                ...(eligibility.sources?.[0] ? { source_ids: [eligibility.sources[0].id] } : {}) }];
            })}>Add substitution</button>
          )}
        </div>
      )}
      {group.published_references && (
        <div className="rounded border border-amber-200 bg-amber-50 p-2 text-xs text-amber-900">
          Published references (read-only, preserved): {group.published_references.map((r) => r.text).join('; ')}
        </div>
      )}
      <Citations object={group} eligibility={eligibility} disabled={disabled} onChange={(c) => update((g) => setCitations(g, c))} />
    </div>
  );
};

const PathwayEditor = ({ pathway, index, eligibility, subjects, disabled, setPathway, onRemove, onDuplicate, canDuplicate }) => {
  const update = (mutate) => setPathway(edit(pathway, mutate));
  const groups = pathway.requirements.filter((item) => !isAnyOf(item)).length;
  return (
    <li className="space-y-3 rounded-xl border border-slate-200 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-slate-900">Pathway {index + 1} <span className="font-mono text-xs text-slate-500">{pathway.id}</span></p>
        <div className="flex gap-2">
          <button type="button" onClick={onDuplicate} disabled={disabled || !canDuplicate} className={smallButton}
            title="Alternatives are expressed as separate pathways">Duplicate as alternative</button>
          <button type="button" onClick={onRemove} disabled={disabled} className={dangerButton}>Remove pathway</button>
        </div>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField label="Label" value={pathway.label} disabled={disabled} className="sm:col-span-2"
          onChange={(v) => update((p) => { p.label = v; })} />
        <NumberField label="Minimum SPM credits (optional)" value={pathway.min_credits} disabled={disabled}
          onChange={(v) => update((p) => setOptionalCount(p, 'min_credits', v))} />
      </div>
      <div className="space-y-2">
        <p className="text-xs font-medium text-slate-600">Minimum number of subjects at a grade (optional)</p>
        {(pathway.min_at_grade ?? []).map((entry, i) => (
          <div key={i} className="grid gap-2 sm:grid-cols-3">
            <NumberField label="Subjects" value={entry.count} disabled={disabled}
              onChange={(v) => update((p) => { p.min_at_grade[i].count = v === '' ? '' : Number(v); })} />
            <SelectField label="At grade or better" value={entry.min_grade} options={MIN_GRADES} format={gradeRequirement} disabled={disabled}
              onChange={(v) => update((p) => { p.min_at_grade[i].min_grade = v; })} />
            <div className="flex items-end">
              <button type="button" disabled={disabled} className={dangerButton} onClick={() => update((p) => {
                p.min_at_grade.splice(i, 1);
                if (!p.min_at_grade.length) delete p.min_at_grade;
              })}>Remove</button>
            </div>
          </div>
        ))}
        {(pathway.min_at_grade?.length ?? 0) < LIMITS.minAtGrade && (
          <button type="button" disabled={disabled} className={smallButton}
            onClick={() => update((p) => { p.min_at_grade = [...(p.min_at_grade ?? []), { min_grade: 'C', count: 5 }]; })}>
            Add grade minimum
          </button>
        )}
      </div>
      <div className="space-y-2">
        <p className="text-xs font-medium text-slate-600">Subject requirements (all must be met)</p>
        {pathway.requirements.map((item, r) => (isAnyOf(item) ? (
          <div key={item.id} className="rounded border border-amber-200 bg-amber-50 p-2 text-xs text-amber-900">
            <span className="font-mono">{item.id}</span>: any-of alternatives — read-only and preserved. Firestore cannot
            store them; express alternatives as separate pathways.
          </div>
        ) : (
          <GroupEditor key={item.id} group={item} eligibility={eligibility} subjects={subjects} disabled={disabled}
            onChange={(next) => update((p) => { p.requirements[r] = next; })}
            onRemove={() => update((p) => { p.requirements.splice(r, 1); })} />
        )))}
        {pathway.requirements.length < LIMITS.requirements && (
          <button type="button" disabled={disabled} className={smallButton}
            onClick={() => update((p) => { p.requirements.push(newGroup(eligibility)); })}>Add subject group</button>
        )}
        {groups === 0 && pathway.min_credits === undefined && !pathway.min_at_grade && (
          <p className="text-xs text-red-700">A pathway needs at least one academic requirement.</p>
        )}
      </div>
      <div className="space-y-2">
        <p className="text-xs font-medium text-slate-600">Additional (non-academic) conditions</p>
        {pathway.conditions.map((condition, c) => (
          <div key={condition.id} className="space-y-2 rounded border border-slate-200 p-2">
            <div className="grid gap-2 sm:grid-cols-4">
              <SelectField label="Kind" value={condition.kind} options={CONDITION_KINDS} disabled={disabled}
                onChange={(v) => update((p) => { p.conditions[c].kind = v; })} />
              <TextField label="Condition" value={condition.text} disabled={disabled} className="sm:col-span-2"
                onChange={(v) => update((p) => { p.conditions[c].text = v; })} />
              <div className="flex items-end">
                <button type="button" disabled={disabled} className={dangerButton}
                  onClick={() => update((p) => { p.conditions.splice(c, 1); })}>Remove</button>
              </div>
            </div>
            <Citations object={condition} eligibility={eligibility} disabled={disabled} required
              onChange={(cit) => update((p) => setCitations(p.conditions[c], cit))} />
          </div>
        ))}
        {pathway.conditions.length < LIMITS.conditions && (
          <button type="button" disabled={disabled} className={smallButton}
            onClick={() => update((p) => { p.conditions.push(newCondition(eligibility)); })}>Add condition</button>
        )}
      </div>
      <div className="space-y-2">
        {pathway.bridging ? (
          <div className="space-y-2 rounded border border-slate-200 p-2">
            <TextField label="Bridging requirement" value={pathway.bridging.text} disabled={disabled} multiline
              onChange={(v) => update((p) => { p.bridging.text = v; })} />
            <Citations object={pathway.bridging} eligibility={eligibility} disabled={disabled} required
              onChange={(cit) => update((p) => setCitations(p.bridging, cit))} />
            <button type="button" disabled={disabled} className={dangerButton} onClick={() => update((p) => { delete p.bridging; })}>
              Remove bridging
            </button>
          </div>
        ) : (
          <button type="button" disabled={disabled} className={smallButton} onClick={() => update((p) => {
            p.bridging = { text: 'Describe the bridging requirement',
              ...(eligibility.sources?.[0] ? { source_ids: [eligibility.sources[0].id] } : {}) };
          })}>Add bridging requirement</button>
        )}
      </div>
      <TextField label="Notes (optional)" value={pathway.notes} disabled={disabled} multiline
        onChange={(v) => update((p) => setOptionalText(p, 'notes', v))} />
      <Citations object={pathway} eligibility={eligibility} disabled={disabled} required
        onChange={(c) => update((p) => setCitations(p, c))} />
    </li>
  );
};

const Card = ({ title, children }) => (
  <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
    <h3 className="text-sm font-bold text-slate-900">{title}</h3>
    {children}
  </section>
);

const EligibilityFormEditor = ({ value, original, onChange, subjects, intakeTokens, disabled }) => {
  const eligibility = value;
  const locked = lockedIds(original);
  const change = (mutate) => onChange(edit(eligibility, mutate));
  const unsupported = unsupportedParts(eligibility);
  const verification = eligibility.verification ?? {};
  const applicability = eligibility.applicability ?? {};
  const statusOptions = EDITABLE_VERIFICATION.includes(verification.status) || !verification.status
    ? EDITABLE_VERIFICATION : [verification.status, ...EDITABLE_VERIFICATION];

  return (
    <div className="space-y-4">
      {unsupported.length > 0 && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <p className="font-semibold">Shown read-only and preserved unchanged:</p>
          <ul className="mt-1 list-disc pl-5">{unsupported.map((part) => <li key={part}>{part}</li>)}</ul>
          <p className="mt-1">Use the advanced JSON editor only if these must change.</p>
        </div>
      )}

      <Card title="Status">
        <div className="grid gap-3 sm:grid-cols-3">
          <SelectField label="Verification status" value={verification.status} options={statusOptions} disabled={disabled}
            onChange={(v) => change((e) => { e.verification.status = v; })} />
          <div className="sm:col-span-2">
            <TextField label="Verification notes (optional)" value={verification.notes} disabled={disabled}
              onChange={(v) => change((e) => setOptionalText(e.verification, 'notes', v))} />
          </div>
        </div>
        <p className="text-xs text-slate-500">“verified” cannot be selected here: it needs an official-source review.
          Provisional rules cannot have unresolved items; incomplete rules must list them.</p>
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="text-sm">
            <p className="text-xs font-medium text-slate-600">Intake applicability</p>
            <p className="mt-1 text-slate-800">{applicability.status} <span className="text-xs text-slate-500">(confirmation is not available here)</span></p>
          </div>
          <fieldset className="sm:col-span-2">
            <legend className="text-xs font-medium text-slate-600">Intakes covered by these rules</legend>
            <div className="mt-1 flex flex-wrap gap-3 text-sm">
              {intakeTokens.map((token) => (
                <label key={token} className="inline-flex items-center gap-1">
                  <input type="checkbox" disabled={disabled || applicability.status === 'confirmed'}
                    checked={(applicability.intakes ?? []).includes(token)}
                    onChange={() => change((e) => {
                      const next = toggle(e.applicability.intakes ?? [], token);
                      e.applicability.intakes = intakeTokens.filter((t) => next.includes(t));
                    })} />
                  {formatIntake(token)}
                </label>
              ))}
            </div>
          </fieldset>
        </div>
        <TextField label="Applicability notes (optional)" value={applicability.notes} disabled={disabled}
          onChange={(v) => change((e) => setOptionalText(e.applicability, 'notes', v))} />
        <TextField label="General notes (optional)" value={eligibility.notes} disabled={disabled} multiline
          onChange={(v) => change((e) => setOptionalText(e, 'notes', v))} />
      </Card>

      <Card title={`SPM pathways (${eligibility.pathways.length}; meeting any one is enough)`}>
        <ol className="space-y-3">
          {eligibility.pathways.map((pathway, p) => (
            <PathwayEditor key={pathway.id} pathway={pathway} index={p} eligibility={eligibility} subjects={subjects}
              disabled={disabled} canDuplicate={eligibility.pathways.length < LIMITS.pathways}
              setPathway={(next) => change((e) => { e.pathways[p] = next; })}
              onRemove={() => change((e) => { e.pathways.splice(p, 1); })}
              onDuplicate={() => change((e) => { e.pathways.splice(p + 1, 0, duplicatePathway(e, e.pathways[p])); })} />
          ))}
        </ol>
        {eligibility.pathways.length < LIMITS.pathways && (
          <button type="button" disabled={disabled} className={smallButton}
            onClick={() => change((e) => { e.pathways.push(newPathway(e)); })}>Add pathway</button>
        )}
      </Card>

      <Card title="Unresolved items">
        {(eligibility.unresolved ?? []).map((entry, u) => (
          <div key={entry.id} className="grid gap-2 sm:grid-cols-5">
            <SelectField label="Kind" value={entry.kind} options={UNRESOLVED_KINDS} disabled={disabled}
              onChange={(v) => change((e) => { e.unresolved[u].kind = v; })} />
            <TextField label={`Text (${entry.id})`} value={entry.text} disabled={disabled} className="sm:col-span-3"
              onChange={(v) => change((e) => { e.unresolved[u].text = v; })} />
            <div className="flex items-end">
              <button type="button" disabled={disabled} className={dangerButton} onClick={() => change((e) => {
                e.unresolved.splice(u, 1);
                if (!e.unresolved.length) delete e.unresolved;
              })}>Remove</button>
            </div>
          </div>
        ))}
        {(eligibility.unresolved?.length ?? 0) < LIMITS.unresolved && (
          <button type="button" disabled={disabled} className={smallButton}
            onClick={() => change((e) => { e.unresolved = [...(e.unresolved ?? []), newUnresolved(e)]; })}>Add unresolved item</button>
        )}
      </Card>

      <Card title="Other (non-SPM) routes — recorded, never evaluated">
        {(eligibility.other_routes ?? []).map((route, r) => (
          <div key={route.id} className="space-y-2 rounded border border-slate-200 p-2">
            <div className="grid gap-2 sm:grid-cols-5">
              <SelectField label="Qualification" value={route.qualification} options={OTHER_ROUTE_QUALIFICATIONS} format={keep} disabled={disabled}
                onChange={(v) => change((e) => { e.other_routes[r].qualification = v; })} />
              <TextField label="Route" value={route.text} disabled={disabled} className="sm:col-span-3"
                onChange={(v) => change((e) => { e.other_routes[r].text = v; })} />
              <div className="flex items-end">
                <button type="button" disabled={disabled} className={dangerButton} onClick={() => change((e) => {
                  e.other_routes.splice(r, 1);
                  if (!e.other_routes.length) delete e.other_routes;
                })}>Remove</button>
              </div>
            </div>
            <Citations object={route} eligibility={eligibility} disabled={disabled} required sourcesOnly
              onChange={(c) => change((e) => { e.other_routes[r].source_ids = c.sourceIds ?? e.other_routes[r].source_ids; })} />
          </div>
        ))}
        {(eligibility.other_routes?.length ?? 0) < LIMITS.otherRoutes && (
          <button type="button" disabled={disabled} className={smallButton}
            onClick={() => change((e) => { e.other_routes = [...(e.other_routes ?? []), newOtherRoute(e)]; })}>Add route</button>
        )}
      </Card>

      <Card title="Sources and owner interpretations">
        <p className="text-xs text-slate-500">Existing entries are locked (provenance). New entries can be added and removed before saving.</p>
        {(eligibility.sources ?? []).map((source, s) => (locked.has(source.id) ? (
          <p key={source.id} className="text-sm text-slate-700"><span className="font-mono text-xs">{source.id}</span> ({source.kind}) {source.title} 🔒</p>
        ) : (
          <div key={source.id} className="grid gap-2 rounded border border-blue-200 bg-blue-50 p-2 sm:grid-cols-6">
            <SelectField label={`Kind (${source.id})`} value={source.kind} options={SOURCE_KINDS} disabled={disabled}
              onChange={(v) => change((e) => { e.sources[s].kind = v; })} />
            <TextField label="Title" value={source.title} disabled={disabled} className="sm:col-span-2"
              onChange={(v) => change((e) => { e.sources[s].title = v; })} />
            <TextField label="https link (optional)" value={source.url} disabled={disabled} className="sm:col-span-2"
              onChange={(v) => change((e) => setOptionalText(e.sources[s], 'url', v))} />
            <TextField label="Accessed (YYYY-MM-DD)" value={source.accessed} disabled={disabled}
              onChange={(v) => change((e) => setOptionalText(e.sources[s], 'accessed', v))} />
            <div className="sm:col-span-6">
              <button type="button" disabled={disabled} className={dangerButton} onClick={() => change((e) => { e.sources.splice(s, 1); })}>Remove new source</button>
            </div>
          </div>
        )))}
        {(eligibility.sources?.length ?? 0) < LIMITS.sources && (
          <button type="button" disabled={disabled} className={smallButton}
            onClick={() => change((e) => { e.sources.push(newSource(e)); })}>Add source</button>
        )}
        {(eligibility.interpretations ?? []).map((entry, i) => (locked.has(entry.id) ? (
          <p key={entry.id} className="text-sm text-slate-700"><span className="font-mono text-xs">{entry.id}</span> (owner, {entry.approved_on}): {entry.text} 🔒</p>
        ) : (
          <div key={entry.id} className="grid gap-2 rounded border border-blue-200 bg-blue-50 p-2 sm:grid-cols-6">
            <TextField label={`Owner interpretation (${entry.id})`} value={entry.text} disabled={disabled} className="sm:col-span-4"
              onChange={(v) => change((e) => { e.interpretations[i].text = v; })} />
            <TextField label="Approved on" value={entry.approved_on} disabled={disabled}
              onChange={(v) => change((e) => { e.interpretations[i].approved_on = v; })} />
            <div className="flex items-end">
              <button type="button" disabled={disabled} className={dangerButton} onClick={() => change((e) => {
                e.interpretations.splice(i, 1);
                if (!e.interpretations.length) delete e.interpretations;
              })}>Remove</button>
            </div>
          </div>
        )))}
        {(eligibility.interpretations?.length ?? 0) < LIMITS.interpretations && (
          <button type="button" disabled={disabled} className={smallButton}
            onClick={() => change((e) => { e.interpretations = [...(e.interpretations ?? []), newInterpretation(e, today())]; })}>
            Add owner interpretation
          </button>
        )}
      </Card>
    </div>
  );
};

export default EligibilityFormEditor;
