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
  positive: 'border-emerald-200 bg-emerald-50 text-emerald-900', caution: 'border-amber-200 bg-amber-50 text-amber-900',
  negative: 'border-red-200 bg-red-50 text-red-900', neutral: 'border-gray-200 bg-gray-50 text-gray-800',
};

const ResourceCard = ({ resource }) => (
  <li className="bg-white rounded-2xl border border-gray-100 p-4 flex flex-col justify-between gap-3 min-w-0">
    <div className="min-w-0">
      <p className="text-[11px] font-bold text-blue-700 uppercase break-words">{resource.platform}</p>
      <p className="font-bold text-gray-900 text-sm leading-snug mt-1 break-words">{resource.title}</p>
      <p className="text-xs text-gray-500 mt-1 break-words">Topic: {resource.subject}</p>
    </div>
    <a href={resource.link} target="_blank" rel="noreferrer noopener"
      className={`w-full sm:w-auto sm:self-start text-center px-4 py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-bold text-xs rounded-xl ${FOCUS}`}>
      Open resource <span aria-hidden="true">↗</span><span className="sr-only"> (opens in a new tab)</span>
    </a>
  </li>
);

const PriorityItem = ({ priority, number, showReason = false }) => (
  <li className="rounded-3xl border border-gray-100 bg-gray-50 p-4 md:p-5 min-w-0">
    <div className="flex items-start gap-3">
      {number !== undefined && (
        <span className="w-8 h-8 shrink-0 rounded-xl bg-blue-600 text-white font-bold text-sm flex items-center justify-center">{number}</span>
      )}
      <div className="flex-1 min-w-0">
        <p className="font-bold text-gray-900 break-words">{priority.title}</p>
        {showReason && <p className="text-xs text-gray-600 mt-1">{priority.reason}</p>}
        {priority.resources.length > 0 ? (
          <ul className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-3">
            {priority.resources.map((resource) => <ResourceCard key={resource.link} resource={resource} />)}
          </ul>
        ) : (
          <p className="text-xs text-gray-500 mt-2">No stored resource covers this item.</p>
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
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-4 border-blue-600"></div>
      </div>
    );
  }
  if (error) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
        <div role="alert" className="p-6 sm:p-8 bg-white rounded-3xl shadow-lg w-full max-w-md border border-gray-100 text-center">
          <h2 className="text-xl font-bold mb-3 text-blue-600">Preparation plan not available</h2>
          <p className="text-gray-600 text-sm mb-6">{error}</p>
          <button type="button" onClick={() => navigate('/recommendation')} className="w-full bg-blue-600 text-white font-bold py-3 rounded-xl">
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
    <div className="min-h-screen bg-gray-50 py-6 sm:py-10 px-3 sm:px-4">
      <div className="max-w-5xl mx-auto bg-white rounded-3xl shadow-lg p-4 sm:p-6 md:p-10 border border-gray-100">
        <Stepper currentStep={5} />
        <header className="mb-6">
          <p className="text-xs font-bold text-blue-600 uppercase tracking-wider break-words">
            {[programme.programme_code, programme.institute, programme.level, programme.campuses].filter(Boolean).join(' · ')}
          </p>
          <h1 className="text-xl sm:text-2xl md:text-3xl font-extrabold text-gray-900 mt-1 break-words">
            {suitable ? 'Preparation plan' : 'Preparation guidance'}: {programme.title}
          </h1>
          {programme.short_description && <p className="text-sm text-gray-600 mt-2">{programme.short_description}</p>}
        </header>

        <section className={`rounded-2xl border-2 p-4 mb-6 ${TONES[STANDING_TONE[standing.status] ?? 'neutral']}`} aria-label="Your standing">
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
          <section className={`rounded-2xl border p-4 mb-6 ${TONES[REQUIREMENTS_TONE[requirements.status] ?? 'neutral']}`} aria-label="Requirement status">
            <p className="text-sm">
              <span className="font-bold">{{ confirmed: 'Confirmed requirements', provisional: 'Provisional requirements', not_established: 'Requirements not established' }[requirements.status] ?? 'Requirements'}: </span>
              {requirements.message}
            </p>
          </section>
        )}

        <section className="mb-8" aria-labelledby="entry">
          <h2 id="entry" className="text-base sm:text-lg font-extrabold text-gray-900 mb-2">Entry requirements</h2>
          {gaps.length === 0 && entry.conditions.length === 0 && !entry.bridging && (
            <p className="text-sm text-gray-600">{standing.academic_requirements_met
              ? 'Your recorded results meet the published academic requirements.'
              : 'No specific unmet requirement can be listed for this programme.'}</p>
          )}
          {gaps.length > 0 && (
            <ul className="space-y-2 mb-3">
              {gaps.map((gap, index) => (
                <li key={`${gap.id ?? gap.kind}-${index}`} className="rounded-2xl border border-red-100 bg-red-50 p-3 text-sm text-red-900 break-words">
                  <span className="font-bold">Not met: </span>{gap.title}
                </li>
              ))}
            </ul>
          )}
          {entry.conditions.length > 0 && (
            <ul className="space-y-2 mb-3">
              {entry.conditions.map((condition) => (
                <li key={condition.id} className="rounded-2xl border border-amber-100 bg-amber-50 p-3 text-sm text-amber-900">
                  <span className="font-bold">Condition: </span>{condition.text}
                </li>
              ))}
            </ul>
          )}
          {entry.bridging && <p className="rounded-2xl bg-amber-50 p-3 text-sm text-amber-900 mb-3"><span className="font-bold">Bridging: </span>{entry.bridging.text}</p>}
          <p className="text-xs text-gray-500">{entry.notice}</p>
        </section>

        {gapSupport.length > 0 && (
          <section className="mb-8" aria-labelledby="gap-support">
            <h2 id="gap-support" className="text-base sm:text-lg font-extrabold text-gray-900 mb-1">Study support for the unmet requirements</h2>
            <p className="text-xs text-gray-500 mb-4">Study support only: it does not meet an entry requirement.</p>
            <ol className="space-y-4">
              {gapSupport.map((priority, index) => <PriorityItem key={`gap-${priority.order}`} priority={priority} number={index + 1} showReason />)}
            </ol>
          </section>
        )}

        <section className="mb-8" aria-labelledby="suggested">
          <h2 id="suggested" className="text-base sm:text-lg font-extrabold text-gray-900 mb-1">Suggested preparation</h2>
          <p className="text-xs text-gray-500 mb-3">Optional first-year topics listed for this programme, in alphabetical order. They are not entry requirements, and no evidence places one above another. {plan.resources_notice}</p>
          {assessment.insight && (
            <p className="rounded-2xl bg-blue-50 border border-blue-100 p-3 text-xs text-blue-900 mb-4">
              {assessment.insight}
              {assessment.demonstration && <span className="block mt-1 font-bold text-purple-800">Demonstration score: local development only.</span>}
            </p>
          )}
          {suggested.length === 0 && <p className="text-sm text-gray-600">No suggested preparation is recorded for this programme yet.</p>}
          <ul className="space-y-4">
            {suggested.map((priority) => <PriorityItem key={`topic-${priority.order}`} priority={priority} />)}
          </ul>
        </section>

        {programme.knowledge_context && (
          <details className="rounded-2xl border border-gray-100 p-4 mb-8">
            <summary className={`cursor-pointer text-sm font-bold text-gray-800 rounded ${FOCUS}`}>What the programme covers</summary>
            <p className="text-sm text-gray-600 mt-2 leading-relaxed">{programme.knowledge_context}</p>
          </details>
        )}

        <p className="text-xs text-gray-500 mb-6">{plan.notice}</p>
        <div className="pt-6 border-t border-gray-100 flex flex-col sm:flex-row justify-between gap-3">
          <button type="button" onClick={() => navigate('/recommendation')} className={`w-full sm:w-auto px-6 py-3 bg-gray-100 hover:bg-gray-200 text-gray-700 font-bold text-xs rounded-2xl ${FOCUS}`}>
            ← Back to recommendations
          </button>
          <div className="flex flex-col sm:flex-row gap-3">
            <button type="button" onClick={() => window.print()} className={`px-5 py-3 border border-gray-300 hover:bg-gray-50 text-gray-700 font-bold text-xs rounded-2xl ${FOCUS}`}>Print / save plan</button>
            {programme.link && (
              <a href={programme.link} target="_blank" rel="noreferrer noopener" className={`px-5 py-3 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs rounded-2xl text-center ${FOCUS}`}>
                Programme page <span aria-hidden="true">↗</span><span className="sr-only"> (opens in a new tab)</span>
              </a>
            )}
            <button type="button" onClick={() => navigate('/dashboard')} className={`px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-bold text-xs rounded-2xl ${FOCUS}`}>Finish</button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PreparationPlan;
