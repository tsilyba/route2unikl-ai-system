// frontend/src/components/admin/RulesEditor.jsx
//
// Structured-eligibility editor with two modes (Admin Batch 2): the form editor (default) and the explicitly
// labelled advanced JSON editor. Controlled: the parent keeps the state from utils/eligibilityForm.js
// (startRulesState / switchRulesMode / currentRules) and receives every change through onChange.
import EligibilityFormEditor from './EligibilityFormEditor';
import { switchRulesMode } from '../../utils/eligibilityForm';

const tab = (active) => `rounded-lg px-3 py-1.5 text-sm font-semibold transition cursor-pointer ${
  active ? 'bg-blue-600 text-white' : 'border border-slate-300 bg-white text-slate-700 hover:bg-slate-100'}`;

const RulesEditor = ({ state, onChange, original, subjects, intakeTokens, disabled }) => (
  <div className="space-y-3">
    <div role="tablist" aria-label="Editor mode" className="flex flex-wrap items-center gap-2">
      <button type="button" role="tab" aria-selected={state.mode === 'form'} disabled={disabled}
        onClick={() => onChange(switchRulesMode(state, 'form'))} className={tab(state.mode === 'form')}>Form editor</button>
      <button type="button" role="tab" aria-selected={state.mode === 'json'} disabled={disabled}
        onClick={() => onChange(switchRulesMode(state, 'json'))} className={tab(state.mode === 'json')}>Advanced: JSON</button>
    </div>
    {state.error && <p role="alert" className="text-sm text-red-700">{state.error}</p>}
    {state.mode === 'form' ? (
      <EligibilityFormEditor value={state.value} original={original} subjects={subjects} intakeTokens={intakeTokens}
        disabled={disabled} onChange={(value) => onChange({ ...state, value, error: null })} />
    ) : (
      <div className="space-y-2">
        <ul className="list-disc space-y-1 rounded-lg border border-amber-200 bg-amber-50 py-2 pl-8 pr-3 text-xs text-amber-900">
          <li>Advanced editing: subjects are canonical catalogue IDs (for example BAHASA_MELAYU); grades from A+ to E.</li>
          <li>Keep the <code>revision</code> you started from; the server increments it.</li>
          <li>Any-of alternatives cannot be stored in Firestore; use separate pathways.</li>
        </ul>
        <label htmlFor="eligibility-json" className="block text-sm font-medium text-slate-700">Eligibility object (JSON)</label>
        <textarea id="eligibility-json" rows={22} value={state.text} spellCheck={false} disabled={disabled}
          onChange={(event) => onChange({ ...state, text: event.target.value, error: null })}
          className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200" />
      </div>
    )}
  </div>
);

export default RulesEditor;
