import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { db, auth } from '../../firebase';
import { doc, runTransaction } from 'firebase/firestore';
import { onAuthStateChanged } from 'firebase/auth';
import Stepper from '../../components/Stepper';
import ApiAuthErrorPanel from '../../components/ApiAuthErrorPanel';
import { ApiAuthError } from '../../utils/apiClient';
import { fetchPreparationPlan } from '../../utils/recommendationApi';
import { JOURNEY_STEP, recordJourneyProgress } from '../../utils/journeyProgress';
import { REQUIREMENTS_TONE, STANDING_TONE, describeStudentApiError, isSuitableList } from '../../utils/recommendations';

// Student Batch 3: the personalised preparation plan comes from GET /api/me/preparation-plan, computed on the server
// from the student's current confirmed results, interests, assessment and the Firestore programme record. Resources
// are the programme's stored references only; nothing is generated, and no bundled JSON is used.

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2';

const TONES = {
  positive: 'border-emerald-700 bg-emerald-50 text-emerald-950', caution: 'border-amber-700 bg-[#fef3c7] text-slate-950',
  negative: 'border-red-700 bg-red-50 text-red-900', neutral: 'border-slate-900 bg-[#fcfaf5] text-slate-900',
};

const ResourceCard = ({ resource }) => (
  <li className="bg-white border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] p-4 flex flex-col justify-between gap-3 min-w-0">
    <div className="min-w-0">
      <p className="text-[11px] font-extrabold text-blue-800 uppercase break-words">{resource.platform}</p>
      <p className="font-black text-slate-950 text-sm leading-snug mt-1 break-words">{resource.title}</p>
      <p className="text-xs text-slate-600 mt-1 break-words">Topic: {resource.subject}</p>
    </div>
    <a href={resource.link} target="_blank" rel="noreferrer noopener"
      className={`w-full sm:w-auto sm:self-start text-center px-4 py-2 bg-[#f5b935] hover:bg-[#facc15] border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] text-slate-950 font-extrabold text-xs uppercase tracking-wider ${FOCUS}`}>
      Open resource <span aria-hidden="true">↗</span><span className="sr-only"> (opens in a new tab)</span>
    </a>
  </li>
);

const PriorityItem = ({ priority, number, showReason = false }) => (
  <li className="border-2 border-slate-900 bg-[#fcfaf5] p-4 md:p-5 min-w-0">
    <div className="flex items-start gap-3">
      {number !== undefined && (
        <span className="w-8 h-8 shrink-0 bg-[#1e3a8a] border-2 border-slate-900 text-white font-black text-sm flex items-center justify-center">{number}</span>
      )}
      <div className="flex-1 min-w-0">
        <p className="font-black text-slate-950 break-words">{priority.title}</p>
        {showReason && <p className="text-xs text-slate-600 mt-1">{priority.reason}</p>}
        {priority.resources.length > 0 ? (
          <ul className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-3">
            {priority.resources.map((resource) => <ResourceCard key={resource.link} resource={resource} />)}
          </ul>
        ) : (
          <p className="text-xs text-slate-500 mt-2">No stored resource covers this item.</p>
        )}
      </div>
    </div>
  </li>
);

const PreparationPlan = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const programId = new URLSearchParams(location.search).get('programId');
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(null);
  const [error, setError] = useState(null);
  const [plan, setPlan] = useState(null);

  useEffect(() => {
    let cancelled = false;
    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      if (!user) {
        navigate('/login');
        return;
      }
      if (!programId) {
        setError('Choose a programme from your recommendations to see its preparation plan.');
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const body = await fetchPreparationPlan(programId);
        if (cancelled) return;
        setPlan(body);
        try {
          // Journey step 5 = "Preparation plan opened" (admin journey labels). Opening or refreshing the plan is NOT
          // completing it (M6-4 LOGIC-02): hasCompletedPreparationPlan is never written here, and an existing value
          // is left unchanged (only currentStep is written, and only when it raises the reached step; LOGIC-01).
          await recordJourneyProgress({ db, doc, runTransaction }, user.uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED);
        } catch {
          // progress tracking only
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiAuthError) setAuthError(err);
        else setError(describeStudentApiError(err));
      } finally {
        if (!cancelled) setLoading(false);
      }
    });
    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [navigate, programId]);

  if (authError) return <ApiAuthErrorPanel error={authError} />;
  if (loading) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] py-12 px-4">
        <div className="max-w-4xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-12 text-center">
          <div className="mx-auto h-9 w-9 rounded-full border-4 border-slate-200 border-t-blue-700 animate-spin" aria-hidden="true" />
        </div>
      </div>
    );
  }
  if (error) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] flex items-center justify-center px-4">
        <div role="alert" className="p-6 sm:p-8 bg-white border-2 border-slate-900 shadow-[6px_6px_0_#0f172a] w-full max-w-md text-center">
          <h2 className="text-xl font-black mb-3 text-slate-950">Preparation plan not available</h2>
          <p className="text-slate-600 text-sm mb-6">{error}</p>
          <button type="button" onClick={() => navigate('/recommendation')} className="w-full bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 font-extrabold py-3 cursor-pointer">
            Back to recommendations
          </button>
        </div>
      </div>
    );
  }

  const { programme, standing, entry_requirements: entry, priorities, assessment, evidence } = plan;
  const gaps = entry.gaps ?? [];
  const gapSupport = priorities.filter((priority) => priority.kind === 'entry_requirement');
  const suggested = priorities.filter((priority) => priority.kind !== 'entry_requirement');
  const requirements = standing.requirements;
  const suitable = isSuitableList(standing.list);
  return (
    <div className="min-h-screen bg-[#fcfaf5] py-6 sm:py-8 px-4 sm:px-6 text-slate-900">
      <div className="max-w-5xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-5 sm:p-8 md:p-10">
        <Stepper currentStep={5} />
        <header className="mb-6">
          <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-blue-50 border border-slate-900 text-blue-800 text-[11px] font-bold uppercase tracking-wide mb-3">
            Step 5 · Prep Plan
          </span>
          <p className="text-xs font-extrabold text-blue-800 uppercase tracking-wider break-words">
            {[programme.programme_code, programme.institute, programme.level, programme.campuses].filter(Boolean).join(' · ')}
          </p>
          <h1 className="text-2xl sm:text-3xl font-black text-slate-950 mt-1 break-words tracking-tight">
            {suitable ? 'Preparation plan' : 'Preparation guidance'}: {programme.title}
          </h1>
          {programme.short_description && <p className="text-sm text-slate-600 mt-2">{programme.short_description}</p>}
        </header>

        <section className={`border-2 p-4 mb-6 ${TONES[STANDING_TONE[standing.status] ?? 'neutral']}`} aria-label="Your standing">
          <p className="text-sm font-bold">{standing.message}</p>
          {!suitable && (
            <p className="text-xs mt-1">This guidance is not an eligibility decision.</p>
          )}
          {standing.in_selected_interests === false && standing.status !== 'eligible_outside_interests' && <p className="text-xs mt-1">This programme is outside your selected interests.</p>}
          <p className="text-[11px] mt-2 opacity-80">
            Based on your saved results, your interests ({evidence.interests.join(', ') || 'none'})
            {assessment.used ? ` and your assessment result in ${assessment.field}` : ''}, checked {evidence.computed_at ? new Date(evidence.computed_at).toLocaleString() : 'now'}.
          </p>
        </section>

        {requirements && (
          <section className={`border-2 p-4 mb-6 ${TONES[REQUIREMENTS_TONE[requirements.status] ?? 'neutral']}`} aria-label="Requirement status">
            <p className="text-sm">
              <span className="font-bold">{{ confirmed: 'Confirmed requirements', provisional: 'Provisional requirements', not_established: 'Requirements not established' }[requirements.status] ?? 'Requirements'}: </span>
              {requirements.message}
            </p>
          </section>
        )}

        <section className="mb-8" aria-labelledby="entry">
          <h2 id="entry" className="text-base sm:text-lg font-black text-slate-950 mb-2">Entry requirements</h2>
          {gaps.length === 0 && entry.conditions.length === 0 && !entry.bridging && (
            <p className="text-sm text-slate-600">{standing.academic_requirements_met
              ? 'Your recorded results meet the published academic requirements.'
              : 'No specific unmet requirement can be listed for this programme.'}</p>
          )}
          {gaps.length > 0 && (
            <ul className="space-y-2 mb-3">
              {gaps.map((gap, index) => (
                <li key={`${gap.id ?? gap.kind}-${index}`} className="border-2 border-red-700 bg-red-50 p-3 text-sm text-red-900 break-words">
                  <span className="font-bold">Not met: </span>{gap.title}
                </li>
              ))}
            </ul>
          )}
          {entry.conditions.length > 0 && (
            <ul className="space-y-2 mb-3">
              {entry.conditions.map((condition) => (
                <li key={condition.id} className="border-2 border-amber-700 bg-[#fef3c7] p-3 text-sm text-slate-950">
                  <span className="font-bold">Condition: </span>{condition.text}
                </li>
              ))}
            </ul>
          )}
          {entry.bridging && <p className="border-2 border-amber-700 bg-[#fef3c7] p-3 text-sm text-slate-950 mb-3"><span className="font-bold">Bridging: </span>{entry.bridging.text}</p>}
          <p className="text-xs text-slate-500">{entry.notice}</p>
        </section>

        {gapSupport.length > 0 && (
          <section className="mb-8" aria-labelledby="gap-support">
            <h2 id="gap-support" className="text-base sm:text-lg font-black text-slate-950 mb-1">Study support for the unmet requirements</h2>
            <p className="text-xs text-slate-500 mb-4">Study support only: it does not meet an entry requirement.</p>
            <ol className="space-y-4">
              {gapSupport.map((priority, index) => <PriorityItem key={`gap-${priority.order}`} priority={priority} number={index + 1} showReason />)}
            </ol>
          </section>
        )}

        <section className="mb-8" aria-labelledby="suggested">
          <h2 id="suggested" className="text-base sm:text-lg font-black text-slate-950 mb-1">Suggested preparation</h2>
          <p className="text-xs text-slate-500 mb-3">Optional first-year topics listed for this programme, in alphabetical order. They are not entry requirements, and no evidence places one above another. {plan.resources_notice}</p>
          {assessment.insight && (
            <p className="bg-blue-50 border-2 border-slate-900 p-3 text-xs text-blue-950 mb-4">
              {assessment.insight}
              {assessment.demonstration && <span className="block mt-1 font-bold text-purple-900">Demonstration score: local development only.</span>}
            </p>
          )}
          {suggested.length === 0 && <p className="text-sm text-slate-600">No suggested preparation is recorded for this programme yet.</p>}
          <ul className="space-y-4">
            {suggested.map((priority) => <PriorityItem key={`topic-${priority.order}`} priority={priority} />)}
          </ul>
        </section>

        {programme.knowledge_context && (
          <details className="border-2 border-slate-900 bg-[#fcfaf5] p-4 mb-8">
            <summary className={`cursor-pointer text-sm font-bold text-slate-900 ${FOCUS}`}>What the programme covers</summary>
            <p className="text-sm text-slate-700 mt-2 leading-relaxed">{programme.knowledge_context}</p>
          </details>
        )}

        <p className="text-xs text-slate-500 mb-6">{plan.notice}</p>
        <div className="pt-6 border-t-2 border-slate-200 flex flex-col sm:flex-row justify-between gap-3">
          <button type="button" onClick={() => navigate('/recommendation')} className={`w-full sm:w-auto px-6 py-3 bg-white border-2 border-slate-900 hover:bg-[#fcfaf5] text-slate-900 font-extrabold text-xs uppercase tracking-wider cursor-pointer ${FOCUS}`}>
            ← Back to recommendations
          </button>
          <div className="flex flex-col sm:flex-row gap-3">
            <button type="button" onClick={() => window.print()} className={`px-5 py-3 bg-white border-2 border-slate-900 hover:bg-[#fcfaf5] text-slate-900 font-extrabold text-xs uppercase tracking-wider cursor-pointer ${FOCUS}`}>Print / save plan</button>
            {programme.link && (
              <a href={programme.link} target="_blank" rel="noreferrer noopener" className={`px-5 py-3 bg-emerald-700 hover:bg-emerald-800 border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] text-white font-extrabold text-xs uppercase tracking-wider text-center ${FOCUS}`}>
                Programme page <span aria-hidden="true">↗</span><span className="sr-only"> (opens in a new tab)</span>
              </a>
            )}
            <button type="button" onClick={() => navigate('/dashboard')} className={`px-6 py-3 bg-[#f5b935] hover:bg-[#facc15] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 font-extrabold text-xs uppercase tracking-wider cursor-pointer ${FOCUS}`}>Finish</button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PreparationPlan;
