import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { db, auth } from '../../firebase';
import { doc, getDoc, runTransaction } from 'firebase/firestore';
import { onAuthStateChanged } from 'firebase/auth';
import Stepper from '../../components/Stepper';
import ApiAuthErrorPanel from '../../components/ApiAuthErrorPanel';
import { ApiAuthError } from '../../utils/apiClient';
import { fetchRecommendations } from '../../utils/recommendationApi';
import { JOURNEY_STEP, recordJourneyProgress } from '../../utils/journeyProgress';
import {
  PROVISIONAL_NOTICE, SCORE_NAME, assessmentLabel, breakdownRows, cardExplanations, claimLabel, claimTone, commonUnmet,
  describeStudentApiError, evidenceMessage, groupedSections, guidanceGroups, hasPositiveOutcome, intakeLabel, intakeName,
  interestLabel, isSuitableList, maximumNote, planActionLabel, planLink, provisionalCount, rankLabel, rankingMessage,
  scoreText, splitUnranked, tiedMessage, unmetText,
} from '../../utils/recommendations';

// Student Batch 3: the authenticated structured recommendations (GET /api/me/recommendations) are the only source.
// Eligibility, ranking and scores come from the backend over the student's confirmed results and the Firestore
// catalogue; nothing is computed here and nothing falls back to bundled JSON or the retired legacy endpoint.

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2';

const Badge = ({ children, tone = 'blue' }) => {
  const tones = {
    blue: 'bg-blue-50 text-blue-800 border-slate-900', green: 'bg-emerald-50 text-emerald-800 border-emerald-700',
    amber: 'bg-[#fef3c7] text-slate-950 border-slate-900', gray: 'bg-[#fcfaf5] text-slate-700 border-slate-400',
    purple: 'bg-purple-100 text-purple-900 border-purple-700', red: 'bg-red-50 text-red-800 border-red-700',
  };
  return <span className={`inline-block max-w-full break-words text-[11px] font-bold px-2.5 py-0.5 border ${tones[tone]}`}>{children}</span>;
};

// One button for every preparation link: a filled "plan" where the academic requirements are met, an outlined
// "guidance" button where they are unmet or uncertain (the destination page states the limitation again).
const PlanButton = ({ listName, programId, onPlan, className = '' }) => {
  const suitable = isSuitableList(listName);
  return (
    <button type="button" onClick={() => onPlan(programId)}
      className={`w-full sm:w-auto inline-flex items-center justify-center gap-1 px-5 py-2.5 border-2 border-slate-900 font-extrabold text-xs uppercase tracking-wider transition cursor-pointer ${FOCUS} ${suitable
        ? 'bg-[#f5b935] hover:bg-[#facc15] text-slate-950 shadow-[2px_2px_0_#0f172a]'
        : 'bg-white hover:bg-[#fef3c7] text-slate-900 shadow-[2px_2px_0_#0f172a]'} ${className}`}>
      {planActionLabel(listName)} <span aria-hidden="true">→</span>
    </button>
  );
};

const ProgrammeHeader = ({ item }) => (
  <div className="min-w-0">
    <div className="flex flex-wrap items-center gap-2 mb-2">
      {item.programme_code && <Badge tone="gray">{item.programme_code}</Badge>}
      {item.institute && <Badge>{item.institute}</Badge>}
      {item.level && <Badge tone="gray">{item.level}</Badge>}
      {item.campuses && <Badge tone="gray">{item.campuses}</Badge>}
    </div>
    <h4 className="text-base sm:text-lg font-bold text-gray-900 leading-snug break-words">{item.title}</h4>
  </div>
);

const Explanations = ({ items }) => (
  <ul className="mt-2 space-y-1 text-xs text-gray-600 list-disc pl-5">
    {items.map((reason, index) => <li key={`${reason.code}-${index}`}>{reason.message ?? reason.code}</li>)}
  </ul>
);

// The same breakdown for every programme with a calculated score (ranked, tied, unranked, explore, conditional).
const ScoreBreakdown = ({ score }) => (
  <details className="rounded-2xl border border-gray-100 p-3 text-xs">
    <summary className={`cursor-pointer font-bold text-gray-700 rounded ${FOCUS}`}>How this score is calculated</summary>
    <ul className="mt-3 divide-y divide-gray-100" aria-label="Score breakdown">
      {breakdownRows(score).map((row) => (
        <li key={row.component} className={`flex items-start justify-between gap-3 py-2 ${row.used ? 'text-gray-800' : 'text-gray-400'}`}>
          <span className="min-w-0">
            <span className="block font-semibold">{row.label}</span>
            <span className="block text-[11px]">Weight {row.weight} · value {row.value}</span>
          </span>
          <span className="shrink-0 text-right font-bold">{row.points}{row.used && <span className="sr-only"> points</span>}</span>
        </li>
      ))}
    </ul>
    <p className="mt-2 text-gray-500">{maximumNote(score)}</p>
    <p className="mt-1 text-gray-500">This score orders programmes whose published requirements you meet. It is not a chance of admission.</p>
  </details>
);

const RecommendationCard = ({ item, assessment, onPlan, listName = 'recommendations', label }) => (
  <article className="bg-[#fcfaf5] p-4 sm:p-5 md:p-6 border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] flex flex-col gap-4 min-w-0">
    <div className="flex flex-col sm:flex-row sm:justify-between sm:items-start gap-3">
      <ProgrammeHeader item={item} />
      <div className="sm:text-right shrink-0">
        <p className="text-xs font-extrabold text-blue-800 uppercase">{label ?? rankLabel(item)}</p>
        <p className="text-2xl font-black text-slate-950 tabular-nums">{scoreText(item.score)}</p>
        <p className="text-[11px] font-medium text-slate-500">{SCORE_NAME}</p>
      </div>
    </div>
    {item.short_description && <p className="text-sm text-slate-600 leading-relaxed">{item.short_description}</p>}
    <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
      <div className="bg-white border border-slate-300 p-3"><dt className="font-extrabold text-slate-500 uppercase text-[10px]">Requirements</dt>
        <dd className="mt-1"><Badge tone={claimTone(item)}>{item.claim === 'verified' ? 'Confirmed' : 'Provisional'}</Badge>
          <span className="block text-slate-800 mt-1">{claimLabel(item)}</span></dd></div>
      <div className="bg-white border border-slate-300 p-3"><dt className="font-extrabold text-slate-500 uppercase text-[10px]">Intake</dt>
        <dd className="text-slate-800 mt-1" title={item.intake?.intended ?? undefined}>{intakeLabel(item.intake)}</dd></div>
      <div className="bg-white border border-slate-300 p-3"><dt className="font-extrabold text-slate-500 uppercase text-[10px]">Interest</dt>
        <dd className="text-slate-800 mt-1">{interestLabel(item)}</dd></div>
      <div className="bg-white border border-slate-300 p-3"><dt className="font-extrabold text-slate-500 uppercase text-[10px]">Assessment</dt>
        <dd className="text-slate-800 mt-1">{assessmentLabel(item, assessment)}</dd></div>
    </dl>
    <ScoreBreakdown score={item.score} />
    {cardExplanations(item).length > 0 && (
      <details className="bg-white border border-slate-300 p-3">
        <summary className={`cursor-pointer text-xs font-bold text-slate-800 ${FOCUS}`}>Requirements and explanations</summary>
        <Explanations items={cardExplanations(item)} />
      </details>
    )}
    <PlanButton listName={listName} programId={item.program_id} onPlan={onPlan} className="sm:self-end" />
  </article>
);

const sectionDetail = (name, item) => {
  if (name === 'excluded') {
    const unmet = item.evaluation?.unmet_requirements ?? [];
    return unmet.length ? unmet.map(unmetText) : (item.reasons ?? []).map((r) => r.message ?? r.code);
  }
  if (name === 'conditional_alternatives') return (item.conditions ?? []).map((c) => c.text);
  if (name === 'other_routes') return (item.routes ?? []).map((r) => r.text);
  return (item.reasons ?? cardExplanations(item)).map((r) => r.message ?? r.code);
};

const SectionItem = ({ name, item, assessment, onPlan }) => {
  const scored = Boolean(item.score) && name !== 'excluded';
  const details = sectionDetail(name, item);
  return (
    <li className="bg-white rounded-2xl border border-gray-100 p-4 flex flex-col gap-3 min-w-0">
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2">
        <div className="min-w-0">
          <p className="font-bold text-gray-900 text-sm break-words">{item.title}</p>
          <p className="text-[11px] text-gray-500 break-words">{[item.programme_code, item.institute, item.level].filter(Boolean).join(' · ')}</p>
        </div>
        {scored && (
          <div className="sm:text-right shrink-0">
            <p className="text-sm font-extrabold text-gray-800">{scoreText(item.score)}</p>
            <p className="text-[10px] text-gray-500">{SCORE_NAME}</p>
          </div>
        )}
      </div>
      {scored && item.claim && (
        <p className="text-xs"><Badge tone={claimTone(item)}>{item.claim === 'verified' ? 'Confirmed' : 'Provisional'}</Badge></p>
      )}
      {scored && <p className="text-xs text-gray-600">{assessmentLabel(item, assessment)}</p>}
      {scored && <ScoreBreakdown score={item.score} />}
      {details.length > 0 && (
        <details>
          <summary className={`cursor-pointer text-xs font-semibold text-blue-700 rounded ${FOCUS}`}>Details</summary>
          <ul className="mt-2 space-y-1 text-xs text-gray-600 list-disc pl-5">
            {details.map((text, index) => <li key={index}>{text}</li>)}
          </ul>
        </details>
      )}
      <PlanButton listName={name} programId={item.program_id} onPlan={onPlan} className="sm:self-start" />
    </li>
  );
};

const GroupedSections = ({ response, onPlan }) => groupedSections(response).map((group) => (
  <section key={group.id} className="mt-8" aria-labelledby={`group-${group.id}`}>
    <h3 id={`group-${group.id}`} className="text-base sm:text-lg font-extrabold text-gray-800 mb-3">{group.title}</h3>
    <div className="space-y-3">
      {group.sections.map((section) => (
        <details key={section.name} className="bg-gray-50 rounded-2xl border border-gray-100 p-3 sm:p-4" open={section.name === 'unranked_eligible'}>
          <summary className={`cursor-pointer font-bold text-gray-800 text-sm rounded ${FOCUS}`}>
            {section.title} <span className="ml-1 text-xs text-gray-500">({section.items.length})</span>
          </summary>
          <p className="text-xs text-gray-500 mt-2 mb-3">{section.note}</p>
          <ul className="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {section.items.map((item) => <SectionItem key={`${section.name}-${item.program_id}`} name={section.name} item={item} assessment={response.assessment} onPlan={onPlan} />)}
          </ul>
        </details>
      ))}
    </div>
  </section>
));

const NoEligibleProgrammes = ({ response, resultsPath, navigate }) => {
  const reasons = commonUnmet(response.excluded);
  const notEstablished = response.requirements_not_established?.length ?? 0;
  return (
    <section className="rounded-3xl border-2 border-amber-200 bg-amber-50 p-4 sm:p-6" aria-labelledby="no-eligible">
      <h2 id="no-eligible" className="text-lg sm:text-xl font-extrabold text-amber-900 mb-2 break-words">No programme can be recommended from your recorded results</h2>
      <p className="text-sm text-amber-900 mb-3">This is based on the published UniKL requirements and the results you entered. It is not a final admission decision.</p>
      {reasons.length > 0 && (
        <>
          <p className="text-sm font-bold text-amber-900">The most common requirement not met:</p>
          <ul className="list-disc pl-5 text-sm text-amber-900 mb-3">
            {reasons.map((r) => <li key={r.text}>{r.text} <span className="text-xs">({r.count} programme{r.count === 1 ? '' : 's'})</span></li>)}
          </ul>
        </>
      )}
      {(response.excluded ?? []).some((item) => item.evaluation?.general_policy_outcome === 'not_met') && (
        <p className="text-sm text-amber-900 mb-3">Programmes with established entry requirements require a pass in both Bahasa Melayu and Sejarah. An absent (TH) or failed (G) result does not count as a pass.</p>
      )}
      {notEstablished > 0 && (
        <p className="text-sm text-amber-900 mb-3">{notEstablished} programme{notEstablished === 1 ? ' has' : 's have'} entry rules that are not established yet, so no statement is made about {notEstablished === 1 ? 'it' : 'them'} either way.</p>
      )}
      <p className="text-sm font-bold text-amber-900">What you can do next</p>
      <ul className="list-disc pl-5 text-sm text-amber-900 mb-4">
        <li>Check that every result you entered is correct.</li>
        <li>Ask UniKL admissions about alternative entry routes and your situation.</li>
        <li>Open the preparation guidance for a programme you are interested in (below).</li>
      </ul>
      <div className="flex flex-col sm:flex-row gap-3">
        <button type="button" onClick={() => navigate(resultsPath)} className={`px-5 py-2.5 bg-white border border-amber-300 text-amber-900 font-bold text-xs rounded-xl ${FOCUS}`}>Review my results</button>
        <button type="button" onClick={() => navigate('/all-programs')} className={`px-5 py-2.5 bg-white border border-amber-300 text-amber-900 font-bold text-xs rounded-xl ${FOCUS}`}>Browse all programmes</button>
      </div>
    </section>
  );
};

const PredictiveGuidance = ({ response, onPlan }) => (
  <section aria-labelledby="predictive">
    <div className="rounded-2xl bg-blue-50 p-4 text-sm text-blue-900 mb-6" id="predictive">{response.notice}</div>
    {guidanceGroups(response.predictive_guidance).map((group) => (
      <details key={group.status} className="bg-gray-50 rounded-2xl border border-gray-100 p-3 sm:p-4 mb-3" open={group.status === 'on_track'}>
        <summary className={`cursor-pointer font-bold text-gray-800 text-sm rounded ${FOCUS}`}>{group.title} <span className="text-xs text-gray-500">({group.items.length})</span></summary>
        <ul className="grid grid-cols-1 lg:grid-cols-2 gap-3 mt-3">
          {group.items.map((item) => (
            <li key={item.program_id} className="bg-white rounded-2xl border border-gray-100 p-4 flex flex-col gap-2 min-w-0">
              <p className="font-bold text-gray-900 text-sm break-words">{item.title}</p>
              <p className="text-[11px] text-gray-500">{[item.programme_code, item.institute].filter(Boolean).join(' · ')}</p>
              {item.interest_match && <p><Badge tone="green">In your selected interests</Badge></p>}
              {(item.evaluation?.unmet_requirements ?? []).length > 0 && (
                <ul className="mt-2 list-disc pl-5 text-xs text-gray-600">
                  {item.evaluation.unmet_requirements.map((u, i) => <li key={i}>To work on: {unmetText(u)}</li>)}
                </ul>
              )}
              <PlanButton listName="predictive_guidance" programId={item.program_id} onPlan={onPlan} className="sm:self-start" />
            </li>
          ))}
        </ul>
      </details>
    ))}
  </section>
);

const Recommendation = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(null);
  const [error, setError] = useState(null);
  const [errorCode, setErrorCode] = useState(null);
  const [response, setResponse] = useState(null);
  const [role, setRole] = useState('');
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let cancelled = false;
    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      if (!user) {
        navigate('/login');
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const userSnap = await getDoc(doc(db, 'users', user.uid));
        if (!cancelled) setRole(userSnap.exists() ? userSnap.data().role || '' : '');
        const body = await fetchRecommendations();
        if (cancelled) return;
        setResponse(body);
        try {
          // Step 4 only if it raises the reached step: revisiting after the plan keeps step 5 (M6-4 LOGIC-01).
          await recordJourneyProgress({ db, doc, runTransaction }, user.uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED,
            { hasViewedRecommendations: true });
        } catch {
          // progress tracking only; the recommendations are already shown
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiAuthError) setAuthError(err);
        else {
          setError(describeStudentApiError(err));
          setErrorCode(err?.code ?? null);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    });
    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [navigate, reload]);

  const resultsPath = role === 'form_4_5' ? '/manual-grade-entry' : '/upload-results';
  const openPlan = (programId) => navigate(planLink(programId));

  if (authError) return <ApiAuthErrorPanel error={authError} />;

  if (loading) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] py-12 px-4">
        <div className="max-w-4xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-12 text-center">
          <div className="mx-auto mb-4 h-9 w-9 rounded-full border-4 border-slate-200 border-t-blue-700 animate-spin" aria-hidden="true" />
          <p className="text-sm font-bold text-slate-700" role="status">Checking the programme requirements against your results...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] flex items-center justify-center px-4">
        <div role="alert" className="p-8 bg-white border-2 border-slate-900 shadow-[6px_6px_0_#0f172a] w-full max-w-md text-center">
          <h2 className="text-xl font-black mb-3 text-slate-950">Recommendations are not available</h2>
          <p className="text-slate-600 text-sm mb-6">{error}</p>
          <div className="flex flex-col gap-3">
            {errorCode === 'ACADEMIC_PROFILE_NOT_READY' ? (
              <button type="button" onClick={() => navigate(resultsPath)} className="w-full bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 font-extrabold py-3 cursor-pointer">Go to my results</button>
            ) : (
              <button type="button" onClick={() => setReload((n) => n + 1)} className="w-full bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 font-extrabold py-3 cursor-pointer">Try again</button>
            )}
            <button type="button" onClick={() => navigate('/dashboard')} className="w-full bg-white border-2 border-slate-900 text-slate-900 font-bold py-3 cursor-pointer">Back to dashboard</button>
          </div>
        </div>
      </div>
    );
  }

  const predictive = response.recommendation_status === 'predictive_guidance';
  const interests = response.interests?.canonical ?? [];
  const split = splitUnranked(response);
  const assessmentUsed = (response.ranking?.components_used ?? []).includes('assessment');
  const provisional = provisionalCount(response);
  const intake = response.intended_intake?.value;
  const showTop = response.recommendations.length > 0 || split.tied.length > 0;
  return (
    <div className="min-h-screen bg-[#fcfaf5] py-6 sm:py-8 px-4 sm:px-6 text-slate-900">
      <div className="max-w-6xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-5 sm:p-8 md:p-10">
        <Stepper currentStep={4} />
        <header className="text-center max-w-3xl mx-auto mb-8">
          <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-blue-50 border border-slate-900 text-blue-800 text-[11px] font-bold uppercase tracking-wide mb-3">
            Step 4 · Matches
          </span>
          <h1 className="text-2xl sm:text-3xl md:text-4xl font-black text-slate-950 tracking-tight break-words">
            {predictive ? 'Your preparation guidance' : 'Your UniKL programme recommendations'}
          </h1>
          <p className="text-slate-600 text-sm mt-2 leading-relaxed">
            Based on your saved results, your interests ({interests.join(', ') || 'none selected'}) and your intake
            {' '}(<span title={intake ?? undefined}>{intakeName(intake)}</span>).
          </p>
          {response.recommendation_status === 'preliminary' && (
            <p className="mt-3"><Badge tone="amber">Preliminary: select a listed intake and complete your results for a final check</Badge></p>
          )}
          {response.ranking?.assessment_demonstration && (
            <p className="mt-3"><Badge tone="purple">Includes a demonstration assessment score (local development only)</Badge></p>
          )}
        </header>

        {!predictive && provisional > 0 && (
          <aside className="border-2 border-amber-700 bg-[#fef3c7] p-4 text-xs sm:text-sm text-slate-950 mb-6" aria-label="About provisional requirements">
            <p className="font-black mb-1">About “Provisional” requirements</p>
            <p>{PROVISIONAL_NOTICE}</p>
          </aside>
        )}

        {predictive ? <PredictiveGuidance response={response} onPlan={openPlan} /> : (
          <>
            {showTop && (
              <section aria-labelledby="recommended">
                <h2 id="recommended" className="text-lg sm:text-xl font-black text-slate-950 mb-2">
                  {response.recommendations.length > 0 ? 'Recommended for you' : 'Your strongest matches'}
                </h2>
                <p className="text-sm text-slate-600 mb-4">{response.recommendations.length > 0
                  ? rankingMessage(response.ranking, response.assessment)
                  : evidenceMessage(response.ranking, response.assessment)}</p>
                {response.recommendations.length > 0 && (
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                    {response.recommendations.map((item) => (
                      <RecommendationCard key={item.program_id} item={item} assessment={response.assessment} onPlan={openPlan} />
                    ))}
                  </div>
                )}
                {split.tied.length > 0 && (
                  <div className={response.recommendations.length > 0 ? 'mt-8' : ''} aria-labelledby="tied">
                    <h3 id="tied" className="text-base sm:text-lg font-black text-slate-950 mb-1">
                      {split.position === 'top' ? 'Tied for the highest matching score' : 'Tied for the next place'} ({split.tied.length})
                    </h3>
                    <p className="text-sm text-slate-600 mb-4">{tiedMessage(split, { assessmentUsed, interestsSelected: interests.length > 0 })}</p>
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                      {split.tied.map((item) => (
                        <RecommendationCard key={item.program_id} item={item} assessment={response.assessment} onPlan={openPlan}
                          listName="unranked_eligible" label={split.position === 'top' ? 'Joint top match' : 'Tied for next place'} />
                      ))}
                    </div>
                  </div>
                )}
              </section>
            )}
            {!showTop && hasPositiveOutcome(response) && (
              <p className="border-2 border-slate-900 bg-blue-50 p-4 text-sm text-blue-950 font-medium">{rankingMessage(response.ranking, response.assessment)}</p>
            )}
            {!hasPositiveOutcome(response) && <NoEligibleProgrammes response={response} resultsPath={resultsPath} navigate={navigate} />}
            <GroupedSections response={response} onPlan={openPlan} />
          </>
        )}

        <p className="mt-10 text-xs text-slate-500 leading-relaxed">{predictive ? '' : response.notice}</p>
        <div className="mt-6 pt-6 border-t-2 border-slate-200 flex flex-col sm:flex-row justify-between gap-3">
          <button type="button" onClick={() => navigate('/dashboard')} className={`w-full sm:w-auto px-6 py-3 bg-white border-2 border-slate-900 text-slate-900 hover:bg-[#fcfaf5] font-extrabold text-xs uppercase tracking-wider cursor-pointer ${FOCUS}`}>
            ← Back to dashboard
          </button>
          {response.recommendations?.[0] && (
            <button type="button" onClick={() => openPlan(response.recommendations[0].program_id)}
              className={`w-full sm:w-auto px-8 py-3 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] hover:bg-[#facc15] text-slate-950 font-extrabold text-xs uppercase tracking-wider cursor-pointer ${FOCUS}`}>
              Next: preparation plan →
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

export default Recommendation;
