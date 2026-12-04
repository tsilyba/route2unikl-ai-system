// frontend/src/components/admin/DraftRecordForm.jsx
//
// The programme record form of a draft (Admin Batch 2; grouped and labelled in the UI refinement): every field of the
// programme contract plus the 2027 catalogue metadata. Controlled (`record`, `onChange`). Category fields offer the
// values already used in the catalogue as suggestions (free text is still accepted: the stored contract is
// unchanged). The server validates everything again (programme contract, unique code, existing active alternatives,
// approved intake tokens, storage limits).
import { useState } from 'react';
import { EMPTY_RESOURCE, MAX_RESOURCES } from '../../utils/adminProgrammes';
import { formatIntake, gradeRequirement } from '../../utils/adminLabels';

const input = 'mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200 disabled:bg-slate-100';
const smallButton = 'rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50 cursor-pointer';

const Marker = ({ optional }) => (optional
  ? <span className="ml-1 text-xs font-normal text-slate-500">(optional)</span>
  : <span className="ml-0.5 text-red-600" aria-hidden="true">*</span>);

const Text = ({ name, label, record, set, disabled, rows = 1, type = 'text', hint, list, optional = false }) => (
  <div className="min-w-0">
    <label htmlFor={`draft-${name}`} className="block text-sm font-medium text-slate-700">{label}<Marker optional={optional} /></label>
    {rows > 1 ? (
      <textarea id={`draft-${name}`} rows={rows} value={record[name] ?? ''} disabled={disabled} required={!optional}
        onChange={(e) => set(name, e.target.value)} className={input} />
    ) : (
      <input id={`draft-${name}`} type={type} value={record[name] ?? ''} disabled={disabled} list={list} required={!optional}
        onChange={(e) => set(name, e.target.value)} className={input} />
    )}
    {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
  </div>
);

const Select = ({ name, label, record, set, options, disabled, empty, format = (v) => v }) => (
  <div className="min-w-0">
    <label htmlFor={`draft-${name}`} className="block text-sm font-medium text-slate-700">{label}<Marker /></label>
    <select id={`draft-${name}`} value={record[name] ?? ''} disabled={disabled} onChange={(e) => set(name, e.target.value)} className={input}>
      {empty && <option value="">{empty}</option>}
      {options.map((option) => <option key={option} value={option}>{format(option)}</option>)}
    </select>
  </div>
);

const Group = ({ title, description, children, columns = 'md:grid-cols-2' }) => (
  <fieldset className="rounded-xl border border-slate-200 p-4">
    <legend className="px-1 text-sm font-bold text-slate-900">{title}</legend>
    {description && <p className="mb-3 text-xs text-slate-600">{description}</p>}
    <div className={`grid gap-4 ${columns}`}>{children}</div>
  </fieldset>
);

const toggle = (list, value) => (list.includes(value) ? list.filter((v) => v !== value) : [...list, value]);

const AlternativePicker = ({ selected, programmes, onChange, disabled }) => {
  const [query, setQuery] = useState('');
  const needle = query.trim().toLowerCase();
  const chosen = programmes.filter((p) => selected.includes(p.program_id));
  const matches = programmes.filter((p) => !selected.includes(p.program_id)
    && (!needle || `${p.title} ${p.programme_code ?? ''}`.toLowerCase().includes(needle)));
  return (
    <div className="space-y-2 md:col-span-2">
      <div className="flex flex-wrap gap-1.5">
        {chosen.length === 0 && <span className="text-xs text-slate-500">None selected.</span>}
        {chosen.map((p) => (
          <button key={p.program_id} type="button" disabled={disabled} onClick={() => onChange(toggle(selected, p.program_id))}
            className="rounded-full bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-800 ring-1 ring-blue-200 hover:bg-blue-100 cursor-pointer">
            {p.title} ×
          </button>
        ))}
      </div>
      <input type="search" aria-label="Search programmes to suggest" placeholder="Search active programmes by title or code"
        value={query} disabled={disabled} onChange={(e) => setQuery(e.target.value)} className={input} />
      <ul className="max-h-44 overflow-y-auto rounded-lg border border-slate-200 text-sm">
        {matches.slice(0, 50).map((p) => (
          <li key={p.program_id}>
            <button type="button" disabled={disabled} onClick={() => onChange(toggle(selected, p.program_id))}
              className="flex w-full justify-between gap-2 px-3 py-1.5 text-left hover:bg-slate-50 cursor-pointer">
              <span className="min-w-0">{p.title}</span><span className="shrink-0 text-xs text-slate-500">{p.programme_code ?? ''}</span>
            </button>
          </li>
        ))}
        {matches.length === 0 && <li className="px-3 py-2 text-xs text-slate-500">No other programmes match.</li>}
      </ul>
    </div>
  );
};

const DraftRecordForm = ({ record, onChange, reference, programmes, disabled }) => {
  const set = (name, value) => onChange({ ...record, [name]: value });
  const resources = record.preparatory_guideline ?? [];
  const categories = reference.categories ?? {};
  const setResource = (index, name, value) =>
    set('preparatory_guideline', resources.map((r, i) => (i === index ? { ...r, [name]: value } : r)));

  return (
    <div className="space-y-5">
      <p className="text-xs text-slate-600">Fields marked <span className="text-red-600">*</span> are required. Every value is checked again by the server when you save.</p>
      {Object.entries(categories).map(([name, values]) => (
        <datalist key={name} id={`draft-options-${name}`}>{values.map((v) => <option key={v} value={v} />)}</datalist>
      ))}

      <Group title="1. Programme identity and catalogue listing">
        <Text name="title" label="Official title" record={record} set={set} disabled={disabled} />
        <Select name="level" label="Level" record={record} set={set} options={reference.levels} disabled={disabled} />
        <Text name="programme_code" label="Programme code" record={record} set={set} disabled={disabled} hint="One letter and two or three digits, for example A99. Must not be used by another programme or draft." />
        <Select name="institute" label="Institute" record={record} set={set} options={reference.institutes} disabled={disabled} empty="Choose…" />
        <Text name="campuses" label="Campus" record={record} set={set} disabled={disabled} />
        <Text name="link" label="Programme page link" record={record} set={set} disabled={disabled} type="url" hint="Must start with https://" />
        <fieldset className="md:col-span-2">
          <legend className="text-sm font-medium text-slate-700">Application intakes<Marker /></legend>
          <div className="mt-1 flex flex-wrap gap-4 text-sm">
            {reference.intake_tokens.map((token) => (
              <label key={token} className="inline-flex items-center gap-1">
                <input type="checkbox" disabled={disabled} checked={(record.application_intakes ?? []).includes(token)}
                  onChange={() => set('application_intakes', reference.intake_tokens.filter((t) =>
                    toggle(record.application_intakes ?? [], token).includes(t)))} />
                {formatIntake(token)}
              </label>
            ))}
          </div>
        </fieldset>
        <Text name="source_document" label="Source document" record={record} set={set} disabled={disabled} hint="The official document that lists this programme and its intakes." />
        <Text name="source_as_at" label="Source dated" record={record} set={set} disabled={disabled} type="date" />
      </Group>

      <Group title="2. Categories" description="Used to match programmes to students' interests. Choose an existing value where one fits; a new value can be typed if needed." columns="md:grid-cols-3">
        <Text name="pathway_category" label="Pathway category" record={record} set={set} disabled={disabled} list="draft-options-pathway_category" />
        <Text name="major_category" label="Major category" record={record} set={set} disabled={disabled} list="draft-options-major_category" />
        <Text name="specialisation" label="Specialisation" record={record} set={set} disabled={disabled} list="draft-options-specialisation" />
      </Group>

      <Group title="3. Description" columns="">
        <Text name="short_description" label="Short description" record={record} set={set} disabled={disabled} rows={2} />
        <Text name="knowledge_context" label="Knowledge context (background for the AI assessment)" record={record} set={set} disabled={disabled} rows={4} />
      </Group>

      <Group title="4. Current recommendation criteria" description="Required by the current programme record format. They would be used by the current student recommendations once publishing becomes possible." columns="md:grid-cols-3">
        <div className="min-w-0">
          <label htmlFor="draft-min_spm_credits" className="block text-sm font-medium text-slate-700">Minimum SPM credits<Marker /></label>
          <input id="draft-min_spm_credits" type="number" min={0} max={20} disabled={disabled} value={record.min_spm_credits ?? 0}
            onChange={(e) => set('min_spm_credits', e.target.value === '' ? '' : Number(e.target.value))} className={input} />
        </div>
        <Select name="min_math_grade" label="Mathematics" record={record} set={set} options={reference.grades} format={gradeRequirement} disabled={disabled} />
        <Select name="min_bm_grade" label="Bahasa Melayu" record={record} set={set} options={reference.grades} format={gradeRequirement} disabled={disabled} />
        <Select name="min_bi_grade" label="English" record={record} set={set} options={reference.grades} format={gradeRequirement} disabled={disabled} />
        <label className="inline-flex items-center gap-2 self-end text-sm text-slate-800 md:col-span-2">
          <input type="checkbox" disabled={disabled} checked={record.requires_science === true}
            onChange={(e) => set('requires_science', e.target.checked)} />
          A science subject is required
        </label>
        <div className="md:col-span-3">
          <Text name="min_requirements_text" label="Requirement text shown to students" record={record} set={set} disabled={disabled} rows={2} />
        </div>
      </Group>

      <Group title="5. Alternative programmes to suggest" description="Active programmes students could consider instead." columns="">
        <AlternativePicker selected={record.alternative_pathway_ids ?? []} programmes={programmes} disabled={disabled}
          onChange={(ids) => set('alternative_pathway_ids', ids)} />
      </Group>

      <Group title={`6. Preparation resources (${resources.length})`} description="Optional learning resources; each needs a title, platform, subject and an https link." columns="">
        {resources.map((resource, index) => (
          <div key={index} className="grid gap-2 rounded-lg border border-slate-200 p-2 sm:grid-cols-2 lg:grid-cols-5">
            {['title', 'platform', 'subject', 'link'].map((name) => (
              <div key={name} className="min-w-0">
                <label htmlFor={`draft-res-${index}-${name}`} className="block text-xs font-medium capitalize text-slate-600">{name}</label>
                <input id={`draft-res-${index}-${name}`} value={resource[name]} disabled={disabled}
                  onChange={(e) => setResource(index, name, e.target.value)} className={input} />
              </div>
            ))}
            <div className="flex items-end">
              <button type="button" disabled={disabled} className={smallButton}
                onClick={() => set('preparatory_guideline', resources.filter((_, i) => i !== index))}>Remove</button>
            </div>
          </div>
        ))}
        <div>
          <button type="button" disabled={disabled || resources.length >= MAX_RESOURCES} className={smallButton}
            onClick={() => set('preparatory_guideline', [...resources, { ...EMPTY_RESOURCE }])}>Add resource</button>
        </div>
      </Group>
    </div>
  );
};

export default DraftRecordForm;
