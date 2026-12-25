// frontend/src/components/student/AcademicProfilePage.jsx
//
// The academic-profile step of the student journey (Student Batch 1), shared by /upload-results (SPM leavers) and
// /manual-grade-entry (Form 4/5). All reads and writes of results go through the backend (identity from the Firebase
// ID token); firestore.rules no longer allow browser writes to results. Readiness, the evidence classification
// (actual SPM results or current school grades), intake feasibility and the assessment gate come from the server.
//
// Continuing to the AI assessment is blocked while there are unsaved changes, an unresolved save conflict, a save in
// progress, a result-slip reading under review, or while the server's assessment gate does not allow it. The
// assessment route checks the same gate on the server, so this is not the only protection.
//
// Result-slip reading (OCR, Student Batch 1B; SPM leavers only): ResultSlipReader shows the server's privacy notice
// and records consent, and offers an upload only when the server reports a provider permitted by policy (none is
// today). A reading stored by the server (provider route or the emulator-only simulation) is shown for review; it
// becomes the profile only when the student corrects and confirms it.
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { onAuthStateChanged } from 'firebase/auth';
import { doc, getDoc, updateDoc } from 'firebase/firestore';
import { auth, capabilities, db } from '../../firebase';
import AcademicProfileForm from './AcademicProfileForm';
import ResultSlipReader from './ResultSlipReader';
import {
  EVIDENCE_LABELS,
  buildPayload,
  checkLabel,
  continueBlocker,
  describeProfileError,
  formFromProfile,
  formSignature,
  intakeTone,
  readinessInfo,
  rowsFromReview,
} from '../../utils/academicProfile';
import {
  confirmOcrDraft,
  discardOcrDraft,
  fetchAcademicProfile,
  fetchAcademicReference,
  saveAcademicProfile,
  simulateOcrDraft,
} from '../../utils/academicProfileApi';

const TONES = {
  success: 'border-emerald-700 bg-emerald-50 text-emerald-950',
  warning: 'border-amber-700 bg-[#fef3c7] text-slate-950',
  error: 'border-red-700 bg-red-50 text-red-900',
  neutral: 'border-slate-900 bg-[#fcfaf5] text-slate-900',
};

const StatusCard = ({ title, text, buttonLabel, onAction }) => (
  <div className="min-h-screen flex items-center justify-center bg-[#fcfaf5] px-4">
    <div className="p-8 bg-white border-2 border-slate-900 shadow-[6px_6px_0_#0f172a] w-full max-w-md text-center" role="alert">
      <h2 className="text-2xl font-black mb-3 text-slate-950">{title}</h2>
      <p className="text-slate-600 text-sm mb-6">{text}</p>
      <button type="button" onClick={onAction}
        className="w-full bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 font-extrabold py-3 hover:bg-[#facc15] transition cursor-pointer">
        {buttonLabel}
      </button>
    </div>
  </div>
);

const ReadinessPanel = ({ readiness, isSchool }) => {
  const info = readinessInfo(readiness.state, readiness.evidence_type);
  return (
    <section className={`border-2 p-5 ${TONES[info.tone]}`} aria-live="polite">
      <p className="text-xs font-extrabold uppercase tracking-wider opacity-80">{isSchool ? 'Your current school grades' : 'Your results'}</p>
      <h3 className="text-lg font-black">{info.title}</h3>
      <p className="mt-1 text-sm">{info.message}</p>
      {readiness.evidence_type && <p className="mt-1 text-xs font-bold">Recorded as: {EVIDENCE_LABELS[readiness.evidence_type]}</p>}
      {readiness.checks.length > 0 && (
        <ul className="mt-3 space-y-1 text-sm">
          {readiness.checks.map((c) => (
            <li key={c.code} className="flex gap-2"><span aria-hidden="true">{c.ok ? '✓' : '○'}</span>
              <span className={c.ok ? '' : 'font-bold'}>{checkLabel(c.code)}</span><span className="sr-only">{c.ok ? '(done)' : '(missing)'}</span></li>
          ))}
        </ul>
      )}
      <p className="mt-3 text-xs opacity-80">{readiness.notice}</p>
    </section>
  );
};

const IntakePanel = ({ intake }) => (
  <section className={`border-2 p-4 text-sm ${TONES[intakeTone(intake.state)]}`} aria-live="polite">
    <h3 className="font-black">Intended intake</h3>
    <p className="mt-1">{intake.message}</p>
  </section>
);

const AcademicProfilePage = ({ requiredRole, studentType, title, deniedMessage, stepper, allowOcr }) => {
  const navigate = useNavigate();
  const isSchool = studentType === 'form_4_5';
  const [page, setPage] = useState({ state: 'loading' });       // loading | ready | missing-profile | error
  const [data, setData] = useState(null);
  const [reference, setReference] = useState(null);
  const [mode, setMode] = useState({ kind: 'edit', key: 0, form: null });
  const [current, setCurrent] = useState(null);                 // the form as the student is editing it
  const [saving, setSaving] = useState(false);
  const [conflict, setConflict] = useState(false);
  const [banner, setBanner] = useState(null);

  const startMode = useCallback((kind, form) => {
    setMode((m) => ({ kind, key: m.key + 1, form }));
    setCurrent(form);
  }, []);

  const load = useCallback(async () => {
    const [ref, profile] = await Promise.all([fetchAcademicReference(), fetchAcademicProfile()]);
    setReference(ref);
    setData(profile);
    startMode('edit', formFromProfile(profile.profile));
  }, [startMode]);

  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      if (!user) {
        navigate('/login');
        return;
      }
      try {
        const userDoc = await getDoc(doc(db, 'users', user.uid));
        if (!userDoc.exists()) {
          setPage({ state: 'missing-profile' });
          return;
        }
        if (userDoc.data().role !== requiredRole) {
          alert(deniedMessage);
          navigate('/dashboard');
          return;
        }
        await load();
        setPage({ state: 'ready' });
      } catch (error) {
        console.error('Loading the academic profile failed:', error?.code || error?.name || error);
        setPage({ state: 'error' });
      }
    });
    return () => unsubscribe();
  }, [navigate, requiredRole, deniedMessage, load]);

  const submit = async (form) => {
    setBanner(null);
    setSaving(true);
    const payload = buildPayload(form, data.profile?.revision ?? null);
    try {
      const updated = mode.kind === 'ocr' ? await confirmOcrDraft(payload) : await saveAcademicProfile(payload);
      setData(updated);
      startMode('edit', formFromProfile(updated.profile));
      setConflict(false);
      if (updated.profile?.results.length) {
        // Journey progress flag on the student's own profile (allowed by firestore.rules); results live in the backend.
        await updateDoc(doc(db, 'users', auth.currentUser.uid), { hasUploadedResults: true }).catch(() => {});
      }
      const what = isSchool ? 'Your current school grades' : 'Your results';
      setBanner({ tone: 'success', text: updated.readiness.ready
        ? `Saved. ${what} are complete. They are recorded as you entered them and have not been independently verified.`
        : `Saved. ${what} are not complete yet; you can finish them later.` });
      return null;
    } catch (error) {
      if (error?.code === 'PROFILE_CHANGED') setConflict(true);
      return describeProfileError(error);
    } finally {
      setSaving(false);
    }
  };

  const reloadLatest = async () => {
    setBanner(null);
    try {
      await load();
      setConflict(false);
      setBanner({ tone: 'neutral', text: 'The latest saved results are shown. Make your changes again and save.' });
    } catch (error) {
      const info = describeProfileError(error);
      setBanner({ tone: 'error', text: `${info.title}. ${info.message}` });
    }
  };

  const runOcrAction = async (action) => {
    setBanner(null);
    try {
      const updated = await action();
      setData(updated);
      startMode('edit', formFromProfile(updated.profile));
    } catch (error) {
      const info = describeProfileError(error);
      setBanner({ tone: 'error', text: `${info.title}. ${info.message}` });
    }
  };

  if (page.state === 'missing-profile') {
    return <StatusCard title="Student profile not found" buttonLabel="Back to Dashboard" onAction={() => navigate('/dashboard')}
      text="We couldn't find your student profile, so your results can't be saved yet. Please return to the dashboard, or sign in again if the problem continues." />;
  }
  if (page.state === 'error') {
    return <StatusCard title="Couldn't load your results" buttonLabel="Try again" onAction={() => window.location.reload()}
      text="We couldn't load your academic profile right now. Please check your connection and that the Route2UniKL server is running, then try again." />;
  }
  if (page.state === 'loading' || !reference || !data) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] py-12 px-4">
        <div className="max-w-4xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-10 text-center">
          <div className="mx-auto mb-4 h-9 w-9 rounded-full border-4 border-slate-200 border-t-blue-700 animate-spin" aria-hidden="true" />
          <p className="text-sm font-bold text-slate-700" role="status">Loading your profile...</p>
        </div>
      </div>
    );
  }

  const draft = data.ocr_draft;
  const legacy = data.legacy_results;
  const dirty = formSignature(current) !== formSignature(formFromProfile(data.profile));
  const blocker = continueBlocker({ dirty, conflict, saving, reviewingDraft: mode.kind === 'ocr', assessment: data.readiness.assessment });

  return (
    <div className="min-h-screen bg-[#fcfaf5] py-6 sm:py-8 px-4 sm:px-6 text-slate-900">
      <div className="max-w-6xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-5 sm:p-8">
        {stepper}
        <h2 className="text-2xl sm:text-3xl font-black text-slate-950 tracking-tight mb-6">{title}</h2>
        {banner && <p role="status" className={`mb-6 border-2 p-3 text-sm font-semibold ${TONES[banner.tone]}`}>{banner.text}</p>}
        {conflict && (
          <div role="alert" className="mb-6 flex flex-col gap-3 border-2 border-red-700 bg-red-50 p-4 text-sm text-red-900 sm:flex-row sm:items-center sm:justify-between">
            <p><strong>Your results were changed elsewhere</strong> (for example in another tab). Nothing was saved here.
              Reloading shows the latest saved results and discards the changes on this page.</p>
            <button type="button" onClick={reloadLatest}
              className="shrink-0 bg-red-700 border-2 border-slate-900 px-4 py-2 font-bold text-white hover:bg-red-800 cursor-pointer">
              Reload latest saved results
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="space-y-4">
            <ReadinessPanel readiness={data.readiness} isSchool={isSchool} />
            {data.profile && <IntakePanel intake={data.readiness.intake} />}

            {allowOcr && !isSchool && (
              <section className="border-2 border-dashed border-slate-400 bg-[#fcfaf5] p-5 text-sm">
                <h3 className="font-black text-slate-950">Reading your result slip</h3>
                {!draft && (
                  <ResultSlipReader disabled={saving || mode.kind === 'ocr'} onReading={(updated) => {
                    setData(updated);
                    // Straight to the review of the new reading; nothing is saved until the student confirms.
                    startMode('ocr', { ...formFromProfile(updated.profile), rows: rowsFromReview(updated.ocr_draft?.entries ?? []), declaration: false });
                    const unclear = updated.ocr_draft?.grades_needing_correction ?? 0;
                    setBanner({ tone: 'success', text: `Your result slip has been read. Review the reading: check every subject and grade, correct anything wrong, then confirm.${unclear ? ` ${unclear === 1 ? '1 grade' : `${unclear} grades`} could not be read clearly and must be chosen by you.` : ''}` });
                  }} />
                )}
                {draft && (
                  <div className="mt-2 space-y-2">
                    <p className="text-slate-700">{draft.expired
                      ? 'A reading of your result slip has expired and can no longer be confirmed. Please enter your results instead; the expired reading is removed when you next save, or you can discard it now.'
                      : 'A reading of your result slip is waiting. Check every subject and grade, correct anything wrong, then confirm.'}</p>
                    {!draft.expired && draft.grades_needing_correction > 0 && (
                      <p className="border-2 border-amber-700 bg-[#fef3c7] p-2 text-slate-900">
                        {draft.grades_needing_correction === 1 ? '1 grade' : `${draft.grades_needing_correction} grades`} could not be read
                        clearly. You will need to choose {draft.grades_needing_correction === 1 ? 'it' : 'them'} before confirming.
                      </p>
                    )}
                    {draft.origin === 'simulated' && <p className="text-xs text-amber-800">Sample reading for development; not from a real result slip.</p>}
                    {draft.origin === 'developer_demo' && <p className="text-xs text-purple-800">Developer demonstration reading of a fictional result slip.</p>}
                    <div className="flex flex-wrap gap-2">
                      {!draft.expired && mode.kind !== 'ocr' && (
                        <button type="button" className="bg-[#1e3a8a] border-2 border-slate-900 px-3 py-2 font-bold text-white hover:bg-blue-900 cursor-pointer"
                          onClick={() => startMode('ocr', { ...formFromProfile(data.profile), rows: rowsFromReview(draft.entries), declaration: false })}>
                          Review the reading
                        </button>
                      )}
                      <button type="button" disabled={saving} className="border-2 border-slate-900 bg-white px-3 py-2 font-bold hover:bg-[#fcfaf5] cursor-pointer"
                        onClick={() => runOcrAction(discardOcrDraft)}>Discard the reading</button>
                    </div>
                  </div>
                )}
                {!draft && capabilities.ocrSimulation && (
                  <button type="button" onClick={() => runOcrAction(simulateOcrDraft)}
                    className="mt-3 border-2 border-amber-700 bg-white px-3 py-2 text-xs font-bold text-amber-900 hover:bg-[#fef3c7] cursor-pointer">
                    Load a sample reading (local development only)
                  </button>
                )}
              </section>
            )}

            {legacy && !data.profile && mode.kind === 'edit' && (
              <section className="border-2 border-slate-900 bg-blue-50 p-5 text-sm text-blue-950">
                <h3 className="font-black">We found results you saved earlier</h3>
                <p className="mt-1">{legacy.note}</p>
                <button type="button" className="mt-3 bg-[#1e3a8a] border-2 border-slate-900 px-3 py-2 font-bold text-white hover:bg-blue-900 cursor-pointer"
                  onClick={() => startMode('edit', { ...(current ?? mode.form), rows: rowsFromReview(legacy.entries) })}>
                  Use them as a starting point
                </button>
              </section>
            )}
          </div>

          <div className="lg:col-span-2 border-2 border-slate-900 bg-[#fcfaf5] p-5 sm:p-6">
            <AcademicProfileForm
              key={mode.key}
              reference={reference}
              initialForm={mode.form}
              studentType={studentType}
              submitLabel={mode.kind === 'ocr' ? 'Confirm these results' : (isSchool ? 'Save my grades' : 'Save my results')}
              onSubmit={submit}
              onChange={setCurrent}
              onCancel={mode.kind === 'ocr' ? () => startMode('edit', formFromProfile(data.profile)) : null}
              intro={mode.kind === 'ocr'
                ? <p className="border-2 border-slate-900 bg-blue-50 p-3 text-sm text-blue-950 font-semibold">Reviewing a result-slip reading. Nothing is saved until you confirm.</p>
                : null}
            />
          </div>
        </div>

        <div className="mt-8 pt-6 border-t-2 border-slate-200 flex flex-col items-end gap-2">
          <button type="button" disabled={Boolean(blocker)} onClick={() => navigate('/ai-assessment')}
            aria-describedby={blocker ? 'continue-blocker' : undefined}
            className="bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] px-7 py-3 font-extrabold text-sm uppercase tracking-wider text-slate-950 hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:shadow-none cursor-pointer">
            Continue to AI assessment →
          </button>
          {blocker && <p id="continue-blocker" className="text-right text-sm font-medium text-slate-600">{blocker}</p>}
        </div>
      </div>
    </div>
  );
};

export default AcademicProfilePage;
