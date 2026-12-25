import { useEffect, useRef, useState } from 'react';
import { db, auth } from '../../firebase';
import { doc, getDoc, runTransaction } from 'firebase/firestore';
import { useNavigate } from 'react-router-dom';
import { onAuthStateChanged } from 'firebase/auth';
import Stepper from '../../components/Stepper';
import ApiAuthErrorPanel from '../../components/ApiAuthErrorPanel';
import { ApiAuthError } from '../../utils/apiClient';
import { fetchAcademicProfile } from '../../utils/academicProfileApi';
import { JOURNEY_STEP, recordJourneyProgress } from '../../utils/journeyProgress';
import { continueBlocker } from '../../utils/academicProfile';
import { fetchCurrentAssessment, saveAssessmentProgress, startAssessment, submitAssessment } from '../../utils/assessmentApi';
import {
  RESULT_CAVEAT, RESULT_USE, SAVE_MESSAGES, answersFromProgress, canStart, describeAssessmentError, isAnswered,
  performanceAreas, progressPayload, resumeIndex, sourceLabel, submissionPayload,
} from '../../utils/assessment';

// Student Batch 2: the assessment is started explicitly by the student and owned by the server. Questions arrive
// without answer keys; the server scores the submitted option indices once. Nothing is generated on page load, and a
// provider failure is shown as a failure (never replaced by fallback questions). Selections are autosaved to the
// server session (revision-checked, so a stale tab never overwrites newer progress) and restored after a refresh.
const AIAssessment = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(null);
  const [profileBlock, setProfileBlock] = useState(null);
  const [role, setRole] = useState('');
  const [view, setView] = useState(null);
  const [answers, setAnswers] = useState({});
  const [currentIdx, setCurrentIdx] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [saveState, setSaveState] = useState(null);       // null | 'saving' | 'saved' | 'error' | 'stale'
  const latestAnswers = useRef({});
  const revision = useRef(0);
  const saveInFlight = useRef(false);
  const savePending = useRef(false);

  // Shows a server view; an in-progress session restores its saved selections and resumes at the first unanswered.
  const showView = (next) => {
    setView(next);
    const session = next?.session;
    if (next?.state === 'in_progress' && session?.questions?.length) {
      const restored = answersFromProgress(session.questions, session.progress);
      latestAnswers.current = restored;
      revision.current = session.progress?.revision ?? 0;
      setAnswers(restored);
      setCurrentIdx(resumeIndex(session.questions, restored));
      setSaveState(null);
    }
  };

  useEffect(() => {
    let cancelled = false;
    const load = async (user) => {
      try {
        const userSnap = await getDoc(doc(db, 'users', user.uid));
        if (!cancelled) setRole(userSnap.exists() ? userSnap.data().role || '' : '');
        const academic = await fetchAcademicProfile();
        if (!academic.readiness?.assessment?.allowed) {
          if (!cancelled) setProfileBlock(continueBlocker({ assessment: academic.readiness?.assessment }));
          return;
        }
        const current = await fetchCurrentAssessment();
        if (!cancelled) showView(current);
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiAuthError) setAuthError(err);
        else setError(describeAssessmentError(err));
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    const unsubscribe = onAuthStateChanged(auth, (user) => {
      if (!user) {
        navigate('/login');
        return;
      }
      load(user);
    });
    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [navigate]);

  // Warn before leaving while answers are not yet saved.
  useEffect(() => {
    if (saveState !== 'saving' && saveState !== 'error') return undefined;
    const warn = (event) => {
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [saveState]);

  // Saves the latest selections; one request at a time, then the newest selections if they changed meanwhile.
  const persist = async () => {
    if (saveInFlight.current) {
      savePending.current = true;
      return;
    }
    const session = view?.session;
    if (!session?.session_id) return;
    saveInFlight.current = true;
    setSaveState('saving');
    try {
      do {
        savePending.current = false;
        const saved = await saveAssessmentProgress(progressPayload(session, latestAnswers.current, revision.current));
        revision.current = saved.progress.revision;
      } while (savePending.current);
      setSaveState('saved');
    } catch (err) {
      savePending.current = false;
      if (err instanceof ApiAuthError) {
        setAuthError(err);
      } else if (err?.code === 'ASSESSMENT_PROGRESS_STALE' && err.detail?.progress) {
        const newer = answersFromProgress(session.questions, err.detail.progress);   // another tab saved first
        latestAnswers.current = newer;
        revision.current = err.detail.progress.revision;
        setAnswers(newer);
        setSaveState('stale');
      } else if (err?.code === 'ASSESSMENT_ALREADY_SUBMITTED' || err?.code === 'ASSESSMENT_SESSION_EXPIRED') {
        setSaveState(null);
        setError(describeAssessmentError(err));
        try {
          showView(await fetchCurrentAssessment());
        } catch {
          // the error above is already shown
        }
      } else {
        setSaveState('error');                // the selections stay on this page; Retry or Submit sends them
      }
    } finally {
      saveInFlight.current = false;
    }
  };

  const select = (index, option) => {
    const next = { ...latestAnswers.current, [index]: option };
    latestAnswers.current = next;
    setAnswers(next);
    persist();
  };

  const run = async (action) => {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (err) {
      if (err instanceof ApiAuthError) setAuthError(err);
      else setError(describeAssessmentError(err));
      if (err?.code === 'ASSESSMENT_PROGRESS_STALE' && err.detail?.progress && view?.session) {
        const newer = answersFromProgress(view.session.questions, err.detail.progress);  // submitted from a stale tab
        latestAnswers.current = newer;
        revision.current = err.detail.progress.revision;
        setAnswers(newer);
        setSaveState('stale');
      }
    } finally {
      setBusy(false);
    }
  };

  const handleStart = () => run(async () => {
    showView(await startAssessment());
  });

  const handleSubmit = () => run(async () => {
    const submitted = await submitAssessment(submissionPayload(view.session, latestAnswers.current, revision.current));
    setSaveState(null);
    setView(submitted);
    const user = auth.currentUser;
    // Step 3 only if it raises the reached step: a retake never lowers it (M6-4 LOGIC-01).
    if (user) await recordJourneyProgress({ db, doc, runTransaction }, user.uid, JOURNEY_STEP.ASSESSMENT_COMPLETED);
  });

  if (authError) return <ApiAuthErrorPanel error={authError} />;

  if (profileBlock) {
    const resultsPath = role === 'form_4_5' ? '/manual-grade-entry' : '/upload-results';
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#fcfaf5] px-4">
        <div role="alert" className="p-8 bg-white border-2 border-slate-900 shadow-[6px_6px_0_#0f172a] w-full max-w-md text-center">
          <h2 className="text-2xl font-black mb-3 text-slate-950">Your results are not ready yet</h2>
          <p className="text-slate-600 text-sm mb-6">{profileBlock}</p>
          <button type="button" onClick={() => navigate(resultsPath)}
            className="w-full bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 font-extrabold py-3 hover:bg-[#facc15] transition cursor-pointer">
            Back to my results
          </button>
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] py-12 px-4">
        <div className="max-w-3xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-12 text-center">
          <div className="mx-auto mb-4 h-9 w-9 rounded-full border-4 border-slate-200 border-t-blue-700 animate-spin" aria-hidden="true" />
          <p className="text-sm font-bold text-slate-700" role="status">Loading your assessment...</p>
        </div>
      </div>
    );
  }

  const session = view?.session;
  const state = view?.state ?? 'not_started';
  const provider = view?.provider;
  const errorBox = error && (
    <p role="alert" className="mb-6 border-2 border-red-700 bg-red-50 p-3 text-sm font-bold text-red-900">{error}</p>
  );

  // ---------------------------------------------------------------- submitted: the server's result (approved design)
  // No overall percentage and no raw marks: a percentage and a bar per area, brief learning notes, and how the result
  // is used. The server keeps the overall score and marks for its own calculations.
  if (state === 'submitted' && session?.result) {
    const areas = performanceAreas(session.result);
    return (
      <div className="min-h-screen bg-[#fcfaf5] py-6 sm:py-8 px-4 sm:px-6 text-slate-900">
        <div className="max-w-3xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-5 sm:p-8">
          <Stepper currentStep={3} />
          <h2 className="text-2xl sm:text-3xl font-black text-slate-950 tracking-tight mb-2">Assessment completed!</h2>
          <p className="text-sm text-slate-600 mb-2">{sourceLabel(session)}</p>
          {session.demonstration && (
            <p className="mb-4 inline-block bg-purple-100 border border-purple-700 px-3 py-1 text-xs font-extrabold text-purple-900 uppercase">Demonstration result</p>
          )}

          <section aria-labelledby="performance-heading" className="mt-4 mb-6">
            <h3 id="performance-heading" className="text-lg font-black text-slate-950 mb-4">Performance by area</h3>
            <ul className="space-y-5">
              {areas.map((area) => (
                <li key={area.label}>
                  <div className="flex justify-between items-baseline mb-1.5">
                    <span className="font-bold text-slate-800">{area.label}</span>
                    <span className="font-black text-[#1e3a8a] tabular-nums">{area.percent}%</span>
                  </div>
                  <div role="progressbar" aria-label={`${area.label} performance`} aria-valuemin={0} aria-valuemax={100}
                    aria-valuenow={area.percent} className="w-full bg-[#fcfaf5] border-2 border-slate-900 h-3 overflow-hidden">
                    <div className={`h-full ${area.kind === 'general' ? 'bg-sky-500' : 'bg-[#1e3a8a]'}`}
                      style={{ width: `${area.percent}%` }} />
                  </div>
                  <p className="mt-1.5 text-sm text-slate-600">{area.insight}</p>
                </li>
              ))}
            </ul>
            <p className="mt-4 text-xs text-slate-500">{RESULT_CAVEAT}</p>
          </section>

          <section aria-labelledby="use-heading" className="mb-6 border-2 border-slate-900 bg-blue-50 p-4">
            <h3 id="use-heading" className="text-sm font-black text-blue-950 mb-1">How this assessment is used</h3>
            <p className="text-sm text-blue-950">{RESULT_USE}</p>
            <p className="mt-2 text-xs text-blue-900">{view.notice}</p>
          </section>

          {errorBox}
          <div className="pt-4 border-t-2 border-slate-200 flex flex-wrap justify-end gap-3">
            <button type="button" onClick={handleStart} disabled={busy || !provider?.configured}
              className="px-6 py-3 bg-white border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] font-extrabold text-sm text-slate-900 hover:bg-[#fcfaf5] disabled:opacity-50 cursor-pointer">
              {busy ? 'Preparing...' : 'Take a new assessment'}
            </button>
            <button type="button" onClick={() => navigate('/recommendation')}
              className="px-7 py-3 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 font-extrabold text-sm uppercase tracking-wider hover:bg-[#facc15] transition cursor-pointer">
              Continue to recommendations →
            </button>
          </div>
        </div>
      </div>
    );
  }

  // ---------------------------------------------------------------- not started / expired: explicit start
  if (canStart(view) || !session?.questions?.length) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] py-6 sm:py-8 px-4 sm:px-6 text-slate-900">
        <div className="max-w-3xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-5 sm:p-8">
          <Stepper currentStep={3} />
          <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-blue-50 border border-slate-900 text-blue-800 text-[11px] font-bold uppercase tracking-wide mb-3">
            Step 3 · Cognitive AI
          </span>
          <h2 className="text-2xl sm:text-3xl font-black text-slate-950 tracking-tight mb-3">Assessment</h2>
          <p className="text-slate-600 mb-4 leading-relaxed">
            Ten short multiple-choice questions on general reasoning and the fields you selected. Your answers are scored
            by the server once you submit.
          </p>
          <p className="mb-4 border-2 border-slate-900 bg-blue-50 p-3 text-xs font-medium text-blue-950">{view?.notice}</p>
          {state === 'expired' && <p className="mb-4 text-sm font-bold text-amber-800">Your previous assessment expired. Start a new one.</p>}
          {provider?.configured && provider.demonstration && (
            <p className="mb-4 inline-block bg-purple-100 border border-purple-700 px-3 py-1 text-xs font-extrabold text-purple-900 uppercase">
              Demonstration questions (local development only)
            </p>
          )}
          {!provider?.configured && (
            <p role="status" className="mb-4 border-2 border-amber-700 bg-[#fef3c7] p-3 text-sm font-semibold text-slate-950">
              The assessment is not available yet. You can continue to your recommendations without it.
            </p>
          )}
          {errorBox}
          <div className="pt-4 border-t-2 border-slate-200 flex flex-wrap justify-end gap-3">
            <button type="button" onClick={() => navigate('/recommendation')}
              className="px-6 py-3 bg-white border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] font-extrabold text-sm text-slate-900 hover:bg-[#fcfaf5] cursor-pointer">
              Skip for now
            </button>
            <button type="button" onClick={handleStart} disabled={busy || !provider?.configured}
              className="px-8 py-3 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 font-extrabold text-sm uppercase tracking-wider hover:bg-[#facc15] transition disabled:bg-slate-200 disabled:text-slate-500 disabled:shadow-none disabled:cursor-not-allowed cursor-pointer">
              {busy ? 'Preparing questions...' : 'Start assessment'}
            </button>
          </div>
        </div>
      </div>
    );
  }

  // ---------------------------------------------------------------- in progress
  const questions = session.questions;
  const currentQuestion = questions[currentIdx];
  const last = currentIdx === questions.length - 1;
  return (
    <div className="min-h-screen bg-[#fcfaf5] py-6 sm:py-8 px-4 sm:px-6 text-slate-900">
      <div className="max-w-3xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-5 sm:p-8">
        <Stepper currentStep={3} />
        <div className="flex flex-wrap justify-between items-center gap-2 mb-2 text-sm font-bold text-slate-500">
          <span className="flex flex-wrap items-center gap-2">
            <span>{currentQuestion.field_label}</span>
            <span className="text-blue-800 bg-blue-50 px-2.5 py-0.5 text-xs font-extrabold border border-slate-900">
              {currentQuestion.mqf_label}
            </span>
          </span>
          <span className="font-pixel-tag text-xs text-slate-900">Q{currentIdx + 1} / {questions.length}</span>
        </div>
        <p className="mb-5 text-xs text-slate-500">{sourceLabel(session)}</p>
        {session.missing_fields?.length > 0 && (
          <p className="mb-4 text-xs font-semibold text-amber-900">
            No current programme information is available for {session.missing_fields.join(' and ')}, so it is not part of this assessment.
          </p>
        )}
        <div className="w-full bg-[#fcfaf5] border-2 border-slate-900 h-3 mb-7 overflow-hidden">
          <div className="bg-[#1e3a8a] h-full transition-all duration-300" style={{ width: `${((currentIdx + 1) / questions.length) * 100}%` }} />
        </div>
        <h3 className="text-xl font-black text-slate-950 mb-6 leading-snug">{currentQuestion.question}</h3>
        <div className="space-y-3" role="radiogroup" aria-label={`Question ${currentIdx + 1}`}>
          {currentQuestion.options.map((option, oIdx) => (
            <button key={oIdx} type="button" role="radio" aria-checked={answers[currentIdx] === oIdx}
              onClick={() => select(currentIdx, oIdx)}
              className={`w-full p-4 text-left border-2 transition font-semibold cursor-pointer ${answers[currentIdx] === oIdx
                ? 'border-blue-700 bg-blue-50 text-slate-950 shadow-[3px_3px_0_#1e3a8a] font-bold'
                : 'border-slate-900 hover:bg-[#fef3c7]/50 bg-white text-slate-800'}`}>
              {option}
            </button>
          ))}
        </div>
        <div className="mt-6 min-h-6 text-xs" aria-live="polite">
          {saveState && (
            <p className={saveState === 'error' ? 'font-bold text-amber-800' : saveState === 'stale' ? 'font-bold text-blue-800' : 'text-slate-500'}>
              {SAVE_MESSAGES[saveState]}
              {saveState === 'error' && (
                <button type="button" onClick={persist} className="ml-2 underline font-extrabold text-amber-900 cursor-pointer">Try again</button>
              )}
            </p>
          )}
        </div>
        <div className="mt-2">{errorBox}</div>
        <div className="pt-4 border-t-2 border-slate-200 flex justify-between gap-3">
          <button type="button" onClick={() => setCurrentIdx(currentIdx - 1)} disabled={currentIdx === 0 || busy}
            className="px-6 py-3 bg-white border-2 border-slate-900 font-extrabold text-sm text-slate-900 hover:bg-[#fcfaf5] disabled:opacity-40 cursor-pointer">
            Previous
          </button>
          {last ? (
            <button type="button" onClick={handleSubmit} disabled={busy || saveState === 'saving' || !isAnswered(questions, answers)}
              className="px-8 py-3 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 font-extrabold text-sm uppercase tracking-wider hover:bg-[#facc15] transition disabled:bg-slate-200 disabled:text-slate-500 disabled:shadow-none cursor-pointer">
              {busy ? 'Submitting...' : 'Submit assessment'}
            </button>
          ) : (
            <button type="button" onClick={() => setCurrentIdx(currentIdx + 1)} disabled={answers[currentIdx] === undefined}
              className="px-8 py-3 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 font-extrabold text-sm uppercase tracking-wider hover:bg-[#facc15] transition disabled:bg-slate-200 disabled:text-slate-500 disabled:shadow-none cursor-pointer">
              Next question →
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

export default AIAssessment;
