// frontend/src/components/student/AcademicProfileForm.jsx
//
// The academic profile form (Student Batch 1), shared by manual entry and the review of a result-slip reading:
// qualification, SPM examination year, intended intake, subjects (canonical catalogue) with controlled grades, and the
// student's declaration. Duplicate subjects cannot be chosen. The parent decides where the values are sent (save or
// confirm) and is told about every change (unsaved-changes tracking); the backend validates the values again,
// classifies them from the account's student type and computes readiness.
//
// Form 4/5 students enter CURRENT SCHOOL GRADES for predictive guidance: never described as SPM results or a slip.
//
// Reviewing a result-slip reading (Student Batch 1B): a grade the reader could not resolve (unclear, ambiguous or
// missing on the slip) is never pre-filled. Its row is highlighted until the student chooses the grade or removes the
// row, and the submit button stays disabled while any remains. The backend refuses any grade outside the list anyway.
import { useState } from 'react';
import SubjectPicker from './SubjectPicker';
import {
  INTAKE_NOT_LISTED,
  checkForm,
  emptyRow,
  examYearOptions,
  intakeChoices,
  qualificationLabel,
  subjectNameFor,
  unresolvedGradeRows,
} from '../../utils/academicProfile';
import { formatIntake } from '../../utils/adminLabels';

const field = 'mt-1 w-full p-2 border rounded-lg text-sm bg-white focus:ring-2 focus:ring-blue-400 disabled:bg-gray-100';

const AcademicProfileForm = ({ reference, initialForm, studentType, submitLabel, onSubmit, onCancel, onChange, intro }) => {
  const [form, setFormState] = useState(initialForm);
  const [pending, setPending] = useState(false);
  const [problems, setProblems] = useState([]);
  const isSchool = studentType === 'form_4_5';
  const isSpm = form.qualification === 'SPM';
  const { notes } = checkForm(form, reference);
  const unresolved = unresolvedGradeRows(form.rows).length;
  const chosen = form.rows.map((r) => r.subjectId).filter(Boolean);
  const intakes = intakeChoices(reference, form.examYear);
  const chosenIntake = intakes.find((i) => i.value === form.intake);
  const qualifications = isSchool ? reference.qualifications.filter((q) => q.value === 'SPM') : reference.qualifications;
  const setForm = (next) => {
    setFormState(next);
    onChange?.(next);
  };
  const setRow = (index, changes) => setForm({ ...form, rows: form.rows.map((r, i) => (i === index ? { ...r, ...changes } : r)) });

  const submit = async (event) => {
    event.preventDefault();
    const { errors } = checkForm(form, reference);
    if (chosenIntake?.incompatible) errors.push('Choose an intake after your SPM year, or "Not listed yet".');
    setProblems(errors);
    if (errors.length) return;
    setPending(true);
    try {
      const failure = await onSubmit(form);
      if (failure) setProblems([failure.title, failure.message, ...failure.reasons].filter(Boolean));
    } finally {
      setPending(false);
    }
  };

  return (
    <form id="academic-profile-form" onSubmit={submit} className="space-y-5">
      {intro}
      {isSchool && (
        <p className="rounded-xl border border-blue-200 bg-blue-50 p-3 text-sm text-blue-900">
          Enter your <strong>current school grades</strong> (latest Form 4/5 examination). They are used for predictive
          preparation guidance only. They are not SPM results and are not used as an SPM qualification.
        </p>
      )}
      <label className="block text-sm font-bold text-gray-700">Qualification
        <select value={form.qualification} disabled={pending || isSchool} className={field}
          onChange={(e) => setForm({ ...form, qualification: e.target.value })}>
          {qualifications.map((q) => <option key={q.value} value={q.value}>{qualificationLabel(q.value)}</option>)}
        </select>
        {isSchool && <span className="mt-1 block text-xs font-normal text-gray-500">Form 4/5 students are on the SPM track.</span>}
      </label>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <label className="block text-sm font-bold text-gray-700">
          {isSchool ? 'Expected SPM year' : 'SPM examination year'}
          <select value={form.examYear} disabled={pending} className={field}
            onChange={(e) => setForm({ ...form, examYear: e.target.value === '' ? '' : Number(e.target.value) })}>
            <option value="">Choose…</option>
            {examYearOptions(reference, studentType).map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
        </label>
        <label className="block text-sm font-bold text-gray-700">Intended UniKL intake
          <select value={form.intake} disabled={pending} className={field}
            onChange={(e) => setForm({ ...form, intake: e.target.value })}>
            <option value="">Choose…</option>
            {intakes.map((i) => (
              <option key={i.value} value={i.value} disabled={i.incompatible}>
                {formatIntake(i.value)}{i.incompatible ? ' (before your SPM results)' : ''}
              </option>
            ))}
            <option value={INTAKE_NOT_LISTED}>Not listed yet (a later intake)</option>
          </select>
        </label>
      </div>
      {chosenIntake?.incompatible && (
        <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          {formatIntake(form.intake)} is in or before your SPM year, so it cannot use that year&apos;s SPM results. Choose a later
          intake or &quot;Not listed yet&quot;.
        </p>
      )}
      {form.intake === INTAKE_NOT_LISTED && (
        <p className="rounded-xl border border-gray-200 bg-white p-3 text-xs text-gray-600">
          Your grades can still be saved and used for preparation guidance. Nothing is said about admission to an intake that
          is not listed yet.
        </p>
      )}

      {!isSpm && (
        <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          Programme matching currently supports SPM results only. You can save your qualification; subject grades are not recorded for it.
        </p>
      )}

      {isSpm && (
        <fieldset className="space-y-2">
          <legend className="text-sm font-bold text-gray-700">{isSchool ? 'Subjects and current school grades' : 'Subjects and grades'}</legend>
          <p className="text-xs text-gray-500">
            Search by subject name (Malay or English) or SPM code. Choose “TH” if you did not sit a subject.
          </p>
          {unresolved > 0 && (
            <p role="alert" className="rounded-xl border-2 border-amber-400 bg-amber-50 p-3 text-sm font-semibold text-amber-900">
              {unresolved === 1 ? '1 grade' : `${unresolved} grades`} could not be read clearly from your slip and
              {unresolved === 1 ? ' is' : ' are'} highlighted below. Choose each grade exactly as shown on your slip, or
              remove the row, before confirming. Check the other grades against your slip too.
            </p>
          )}
          {form.rows.map((row, index) => {
            const needsGrade = row.gradeUnresolved && !row.grade;
            return (
            <div key={index} className={`rounded-xl border p-2 shadow-sm ${needsGrade ? 'border-2 border-amber-400 bg-amber-50' : 'bg-white'}`}>
              {row.originalText && (
                <p className="mb-1 text-xs text-gray-500">
                  Read as: <span className="font-semibold">{row.originalText}</span> ({row.originalGrade || 'no grade'})
                  {!row.subjectId && row.suggestions?.length > 0 && (
                    <span> · Did you mean:{' '}
                      {row.suggestions.map((id) => (
                        <button key={id} type="button" onClick={() => setRow(index, { subjectId: id })}
                          className="mr-1 font-semibold text-blue-600 underline cursor-pointer">{subjectNameFor(reference.subjects, id)}</button>
                      ))}
                    </span>
                  )}
                  {!row.subjectId && !row.suggestions?.length && <span> · Not recognised: choose the subject yourself.</span>}
                </p>
              )}
              {needsGrade && (
                <p id={`grade-help-${index}`} className="mb-1 text-xs font-bold text-amber-800">
                  ⚠ Grade not clear on the slip{row.originalGrade ? ` (read as “${row.originalGrade}”)` : ' (no grade read)'}: choose the grade shown on your slip, or remove this row.
                </p>
              )}
              {row.gradeUnresolved && row.grade && (
                <p className="mb-1 text-xs text-green-700">Grade chosen by you.</p>
              )}
              <div className="flex gap-2">
                <SubjectPicker subjects={reference.subjects} value={row.subjectId} excludeIds={chosen} disabled={pending}
                  label={`Subject ${index + 1}`} onChange={(id) => setRow(index, { subjectId: id })} />
                <select aria-label={`Grade for subject ${index + 1}`} value={row.grade} disabled={pending}
                  aria-invalid={needsGrade || undefined} aria-describedby={needsGrade ? `grade-help-${index}` : undefined}
                  onChange={(e) => setRow(index, { grade: e.target.value })}
                  className={`w-24 p-2 border rounded-lg text-center font-black text-blue-600 bg-white focus:ring-2 focus:ring-blue-400 ${needsGrade ? 'border-2 border-amber-500' : ''}`}>
                  <option value="">Grade</option>
                  {reference.grades.map((g) => <option key={g} value={g}>{g}</option>)}
                  <option value={reference.absent_grade}>TH (did not sit)</option>
                </select>
                <button type="button" aria-label={`Remove subject ${index + 1}`} disabled={pending}
                  onClick={() => setForm({ ...form, rows: form.rows.filter((_, i) => i !== index) })}
                  className="px-2 text-gray-400 hover:text-red-600 cursor-pointer">✕</button>
              </div>
            </div>
            );
          })}
          <button type="button" disabled={pending || form.rows.length >= reference.max_results}
            onClick={() => setForm({ ...form, rows: [...form.rows, emptyRow()] })}
            className="text-xs font-bold text-blue-600 hover:underline disabled:text-gray-400 disabled:no-underline cursor-pointer">
            + Add another subject
          </button>
          {form.rows.length >= reference.max_results && <p className="text-xs text-gray-500">You can enter up to {reference.max_results} subjects.</p>}
        </fieldset>
      )}

      {isSpm && (
        <label className="flex items-start gap-3 rounded-xl border border-blue-100 bg-blue-50 p-3 text-sm text-gray-800">
          <input type="checkbox" checked={form.declaration} disabled={pending} className="mt-1 h-4 w-4"
            onChange={(e) => setForm({ ...form, declaration: e.target.checked })} />
          {isSchool ? (
            <span>
              I confirm that I have entered <strong>all</strong> my subjects and my latest school grades as reported by my school.
              <span className="block text-xs text-gray-500">This confirms completeness only. These grades are not SPM results and are not an eligibility decision.</span>
            </span>
          ) : (
            <span>
              I confirm that I have entered <strong>all</strong> my SPM subjects and grades exactly as shown on my result slip.
              <span className="block text-xs text-gray-500">This confirms completeness only. It is not an eligibility decision, and your results are not checked against an official slip.</span>
            </span>
          )}
        </label>
      )}

      {notes.length > 0 && (
        <ul className="list-disc space-y-1 rounded-xl border border-amber-200 bg-amber-50 py-2 pl-8 pr-3 text-sm text-amber-900">
          {notes.map((n) => <li key={n}>{n}</li>)}
        </ul>
      )}
      {problems.length > 0 && (
        <ul role="alert" className="list-disc space-y-1 rounded-xl border border-red-200 bg-red-50 py-2 pl-8 pr-3 text-sm text-red-800">
          {problems.map((p) => <li key={p}>{p}</li>)}
        </ul>
      )}

      <div className="flex flex-col gap-3 sm:flex-row">
        <button type="submit" disabled={pending || unresolved > 0}
          aria-describedby={unresolved > 0 ? 'unresolved-grades-blocker' : undefined}
          className="flex-1 py-3 bg-green-600 text-white font-bold rounded-xl shadow-lg hover:bg-green-700 transition disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer">
          {pending ? 'Saving…' : submitLabel}
        </button>
        {onCancel && (
          <button type="button" disabled={pending} onClick={onCancel}
            className="py-3 px-6 border border-gray-300 bg-white font-bold rounded-xl hover:bg-gray-50 cursor-pointer">Cancel</button>
        )}
      </div>
      {unresolved > 0 && (
        <p id="unresolved-grades-blocker" className="text-sm font-semibold text-amber-800">
          Choose the {unresolved === 1 ? 'highlighted grade' : `${unresolved} highlighted grades`} (or remove {unresolved === 1 ? 'that row' : 'those rows'}) to continue.
        </p>
      )}
    </form>
  );
};

export default AcademicProfileForm;
