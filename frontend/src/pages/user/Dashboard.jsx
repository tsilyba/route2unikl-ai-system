import { useState, useEffect } from 'react';
import { db, auth } from '../../firebase';
import { collection, getDocs, doc, getDoc } from 'firebase/firestore';
import { activeProgrammes } from '../../utils/programmeCatalogue';
import StudentAnnouncements from '../../components/student/StudentAnnouncements';
import { Link, useNavigate } from 'react-router-dom';
import { hasAdminClaim } from '../../utils/adminClaims';
import { onAuthStateChanged } from 'firebase/auth';

const ROLE_LABELS = {
  spm_leaver: 'SPM Leaver',
  form_4_5: 'Upper Secondary Student',
};

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2';

const Dashboard = () => {
  const [programs, setPrograms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [userRole, setUserRole] = useState(null);
  const [userProfile, setUserProfile] = useState(null);
  // M6-2: a student account without a profile (created before profiles existed) is offered profile completion;
  // administrators are never asked to create a student profile.
  const [profileMissing, setProfileMissing] = useState(false);

  const navigate = useNavigate();

  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      if (user) {
        try {
          const userDoc = await getDoc(doc(db, "users", user.uid));
          if (userDoc.exists()) {
            const data = userDoc.data();
            setUserProfile(data);
            setUserRole(data.role);
          } else if (!(await hasAdminClaim(user).catch(() => false))) {
            setProfileMissing(true);
          }
        } catch (err) {
          console.error("Error fetching user role:", err);
        }
      }
    });

    return () => unsubscribe();
  }, []);

  // Fetch Programs Effect (unchanged)
  useEffect(() => {
    const fetchPrograms = async () => {
      try {
        const querySnapshot = await getDocs(collection(db, 'programs'));
        const programsList = activeProgrammes(querySnapshot.docs); // archived programmes are not shown (M5-1)

        setPrograms(programsList);
        setLoading(false);
      } catch (error) {
        console.error('Error fetching programs:', error);
        setError(error.message);
        setLoading(false);
      }
    };

    fetchPrograms();
  }, []);

  // THE TRAFFIC COP FUNCTION: Routes the user based on their state
  const handleStartAssessment = () => {
    if (profileMissing) {
      navigate('/complete-profile');
      return;
    }
    if (!userRole) {
      alert("Still verifying your account details. Please wait a moment.");
      return;
    }

    if (userRole === 'spm_leaver') {
      navigate('/profile-ingestion');
    } else if (userRole === 'form_4_5') {
      navigate('/profile-ingestion');
    } else {
      alert("Role not recognized. Please contact support.");
    }
  };

  if (error) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] py-12 px-4">
        <div className="max-w-4xl mx-auto border-2 border-red-700 bg-red-50 p-6 text-red-800 font-semibold shadow-[4px_4px_0_#991b1b]" role="alert">
          Error: {error}
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] py-12 px-4">
        <div className="max-w-6xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-12 text-center">
          <div className="mx-auto mb-4 h-9 w-9 rounded-full border-4 border-slate-200 border-t-blue-700 animate-spin" aria-hidden="true" />
          <p className="text-sm font-bold text-slate-700" role="status">Loading...</p>
        </div>
      </div>
    );
  }

  // Build real 5-step journey state strictly from Firestore user fields
  const rawStep = Number.isInteger(userProfile?.currentStep) && userProfile.currentStep >= 1 && userProfile.currentStep <= 5
    ? userProfile.currentStep
    : 0;
  const interests = Array.isArray(userProfile?.chosenInterests) ? userProfile.chosenInterests.filter(Boolean) : [];
  const isFormStudent = userRole === 'form_4_5';

  const step1Done = Boolean(userProfile?.hasCompletedProfile) || interests.length > 0 || rawStep >= 2;
  const step2Done = Boolean(userProfile?.hasUploadedResults) || rawStep >= 3;
  const step3Done = rawStep >= 4 || Boolean(userProfile?.hasViewedRecommendations);
  const step4Done = Boolean(userProfile?.hasViewedRecommendations) || rawStep >= 5 || Boolean(userProfile?.hasCompletedPreparationPlan);
  const step5Done = Boolean(userProfile?.hasCompletedPreparationPlan);

  const steps = [
    {
      num: 1,
      title: 'Interest',
      completed: step1Done,
      unlocked: !profileMissing,
      badge: step1Done ? (interests[0] || 'Interests Saved') : 'Choose Field',
      subtitle: step1Done
        ? (interests.length > 1 ? `Also: ${interests[1]}` : 'Career cluster selected')
        : 'Pick up to 2 areas of interest',
      actionLabel: step1Done ? 'Edit' : 'Start',
      path: '/profile-ingestion',
    },
    {
      num: 2,
      title: isFormStudent ? 'Examination Grades' : 'Academic Results',
      completed: step2Done,
      unlocked: step1Done,
      badge: step2Done
        ? (isFormStudent ? 'Grades Saved' : 'Results Saved')
        : (isFormStudent ? 'Manual Entry' : 'Upload Slip'),
      subtitle: step2Done
        ? (isFormStudent ? 'Latest exam grades recorded' : 'SPM grades verified')
        : (isFormStudent ? 'Enter latest exam subjects & grades' : 'Upload SPM slip or enter grades'),
      actionLabel: step2Done
        ? (isFormStudent ? 'Edit Grades' : 'View Slip')
        : (isFormStudent ? 'Enter Grades' : 'Upload'),
      path: isFormStudent ? '/manual-grade-entry' : '/upload-results',
    },
    {
      num: 3,
      title: 'AI Assessment',
      completed: step3Done,
      unlocked: step2Done,
      badge: step3Done ? 'Completed' : (step2Done ? 'Ready to Start' : 'Locked'),
      subtitle: step3Done ? 'Aptitude responses recorded' : 'Scenario-based aptitude test',
      actionLabel: step3Done ? 'Retake' : 'Start Test',
      path: '/ai-assessment',
    },
    {
      num: 4,
      title: 'Recommendation',
      completed: step4Done,
      unlocked: step3Done,
      badge: step4Done ? 'Matches Ready' : (step3Done ? 'Ready to View' : 'Locked'),
      subtitle: step4Done ? 'Eligible UniKL pathways generated' : 'Complete AI assessment first',
      actionLabel: 'View Matches',
      path: '/recommendation',
    },
    {
      num: 5,
      title: 'Preparation Plan',
      completed: step5Done,
      unlocked: step4Done,
      badge: step5Done ? 'Plan Unlocked' : (step4Done ? 'Ready to Open' : 'Locked'),
      subtitle: step5Done ? 'Recommended courses & resources' : 'View recommendations first',
      actionLabel: 'Open Plan',
      path: '/preparation-plan',
    },
  ];

  const completedCount = steps.filter((s) => s.completed).length;
  const overallPercent = Math.round((completedCount / steps.length) * 100);
  const filledBlocks = Math.round(overallPercent / 10);
  const firstCurrentNum = steps.find((s) => !s.completed && s.unlocked)?.num ?? null;
  const firstName = userProfile?.name?.trim().split(/\s+/)[0] || '';
  const allComplete = completedCount === steps.length;
  const recommendationsReady = step4Done;

  return (
    <div className="min-h-screen bg-[#fcfaf5] py-6 sm:py-8 px-4 sm:px-6 text-slate-900">
      <div className="mx-auto w-full max-w-6xl space-y-6">

        {/* Incomplete Profile Alert (TC006.2) */}
        {profileMissing && (
          <div
            className="border-2 border-slate-900 bg-[#fef3c7] p-4 text-slate-900 text-sm sm:text-base shadow-[3px_3px_0_#0f172a]"
            role="status"
          >
            Your account does not have a student profile yet.{' '}
            <Link to="/complete-profile" className="font-extrabold underline hover:text-blue-800">
              Complete your profile
            </Link>{' '}
            to continue.
          </div>
        )}

        {/* Compact Hero Banner */}
        <section className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-6 sm:p-8">
          <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
            <div className="max-w-2xl">
              <div className="flex flex-wrap items-center gap-2 mb-3.5">
                {userRole && ROLE_LABELS[userRole] && (
                  <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-[#fef3c7] border border-slate-900 text-slate-900 text-[11px] font-bold uppercase tracking-wide">
                    {ROLE_LABELS[userRole]}
                  </span>
                )}
                <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-[#fcfaf5] border border-slate-900 text-slate-700 text-[11px] font-normal uppercase tracking-wide">
                  {completedCount} of 5 Steps Completed
                  {allComplete ? ' · Pathway Unlocked' : ''}
                </span>
              </div>

              <h1 className="text-2xl sm:text-4xl font-black tracking-tight leading-tight text-slate-950">
                {recommendationsReady ? (
                  <>
                    Welcome back, <span className="text-blue-700">{firstName || 'Student'}</span>!
                    <br />
                    Your roadmap is ready.
                  </>
                ) : completedCount > 0 ? (
                  <>
                    Welcome back, <span className="text-blue-700">{firstName || 'Student'}</span>!
                    <br />
                    Keep going.
                  </>
                ) : (
                  'Ready to discover your best path?'
                )}
              </h1>

              {!recommendationsReady && (
                <p className="mt-2.5 text-sm sm:text-base text-slate-600 leading-relaxed max-w-xl">
                  Your journey to UniKL starts here. Follow the 5 steps below to get personalised programme recommendations and learning resources.
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-3 shrink-0">
              {recommendationsReady ? (
                <>
                  <button
                    type="button"
                    onClick={() => navigate('/recommendation')}
                    className={`inline-flex items-center gap-2 px-5 py-3 text-sm font-extrabold text-slate-950 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition cursor-pointer ${FOCUS}`}
                  >
                    <span>View My Recommendations</span>
                    <span aria-hidden="true">→</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate('/ai-assessment')}
                    className={`inline-flex items-center px-5 py-3 text-sm font-bold text-slate-900 bg-white border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] hover:bg-[#fcfaf5] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition cursor-pointer ${FOCUS}`}
                  >
                    Retake Assessment
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={handleStartAssessment}
                  className={`inline-flex items-center gap-2 px-6 py-3.5 text-sm sm:text-base font-extrabold text-slate-950 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition cursor-pointer ${FOCUS}`}
                >
                  <span>Start Assessment</span>
                  <span aria-hidden="true">→</span>
                </button>
              )}
            </div>
          </div>
        </section>

        {/* 5-Step Journey Roadmap */}
        <section className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-6 sm:p-8">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
            <div>
              <h2 className="text-lg sm:text-xl font-black text-slate-950 tracking-tight">
                Your 5-Step Roadmap
              </h2>
              <p className="text-sm text-slate-600 mt-0.5">
                Track your academic matching milestones from verification to intake readiness.
              </p>
            </div>

            {/* Segmented 10-block progress indicator */}
            <div
              className="flex items-center gap-3 self-start sm:self-center bg-[#fcfaf5] border-2 border-slate-900 px-3.5 py-2 shrink-0"
              role="progressbar"
              aria-valuenow={overallPercent}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="Overall journey progress"
            >
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-600">
                Overall Progress
              </span>
              <div className="flex items-center gap-1" aria-hidden="true">
                {Array.from({ length: 10 }, (_, idx) => (
                  <span
                    key={idx}
                    className={`h-3.5 w-2.5 border border-slate-900 ${
                      idx < filledBlocks
                        ? allComplete
                          ? 'bg-emerald-500'
                          : 'bg-blue-600'
                        : 'bg-white'
                    }`}
                  />
                ))}
              </div>
              <span className={`text-xs font-black tabular-nums ${allComplete ? 'text-emerald-700' : 'text-blue-700'}`}>
                {overallPercent}%
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
            {steps.map((step) => {
              const isCurrent = step.num === firstCurrentNum;
              const isLocked = !step.unlocked && !step.completed;

              const cardStyle = step.completed
                ? 'border-emerald-700 bg-emerald-50/40 shadow-[3px_3px_0_#047857]'
                : isCurrent
                  ? 'border-blue-700 bg-blue-50/50 shadow-[3px_3px_0_#1d4ed8]'
                  : isLocked
                    ? 'border-slate-300 bg-slate-50/80 opacity-80'
                    : 'border-slate-900 bg-white shadow-[3px_3px_0_#0f172a]';

              const stepLabelStyle = step.completed
                ? 'text-emerald-700'
                : isCurrent
                  ? 'text-blue-700'
                  : 'text-slate-500';

              const statusBadgeStyle = step.completed
                ? 'bg-white border border-emerald-700 text-emerald-800'
                : isCurrent
                  ? 'bg-white border border-blue-700 text-blue-800'
                  : 'bg-slate-100 border border-slate-300 text-slate-500';

              const actionStyle = step.completed
                ? 'text-emerald-800 hover:text-emerald-950'
                : isCurrent
                  ? 'text-blue-800 hover:text-blue-950'
                  : 'text-slate-400';

              return (
                <div
                  key={step.num}
                  className={`flex flex-col justify-between border-2 p-4 transition ${cardStyle}`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-3">
                      <span className={`text-[11px] font-extrabold tracking-wider uppercase ${stepLabelStyle}`}>
                        Step {step.num}
                      </span>
                      {step.completed ? (
                        <span
                          className="h-5 w-5 bg-emerald-700 text-white flex items-center justify-center text-xs font-black"
                          aria-label="Completed"
                        >
                          ✓
                        </span>
                      ) : isLocked ? (
                        <span className="text-[10px] font-extrabold uppercase tracking-wider text-slate-400">
                          Locked
                        </span>
                      ) : (
                        <span
                          className="h-3.5 w-3.5 bg-blue-600 border border-slate-900"
                          aria-label="In progress"
                        />
                      )}
                    </div>

                    <p className={`font-black text-sm leading-tight ${isLocked ? 'text-slate-500' : 'text-slate-950'}`}>
                      {step.title}
                    </p>

                    <span className={`mt-2.5 inline-block max-w-full truncate px-2.5 py-0.5 text-xs font-bold ${statusBadgeStyle}`}>
                      {step.badge}
                    </span>

                    <p className="mt-2.5 text-xs text-slate-600 leading-relaxed min-h-[2rem]">
                      {step.subtitle}
                    </p>
                  </div>

                  <div className="mt-3 pt-2.5 border-t border-slate-200/80">
                    {isLocked ? (
                      <span className="inline-flex items-center text-xs font-semibold text-slate-400">
                        Locked
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => navigate(step.path)}
                        className={`w-full flex items-center justify-between text-xs font-extrabold cursor-pointer transition ${actionStyle} ${FOCUS}`}
                      >
                        <span>{step.actionLabel}</span>
                        <span aria-hidden="true">›</span>
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* M5-2 / UC_021: Published announcements (public API; drafts and archived never shown) */}
        <div className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] overflow-hidden">
          <StudentAnnouncements />
        </div>

        {/* Programs Offered Section */}
        <section className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-6 sm:p-8">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2 mb-6">
            <div>
              <h3 className="text-xl sm:text-2xl font-black text-slate-950 tracking-tight">Programs Available at UniKL</h3>
              <p className="text-slate-600 text-sm">Explore programs across our 12 campuses</p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/all-programs')}
              className={`self-start sm:self-auto text-sm font-extrabold text-blue-700 hover:text-blue-900 hover:underline cursor-pointer ${FOCUS}`}
            >
              View all {programs.length} programs →
            </button>
          </div>

          {/* Horizontal Scroll Container */}
          <div className="flex overflow-x-auto pb-4 space-x-4 snap-x snap-mandatory">
            {programs.length === 0 ? (
              <p className="text-slate-400 italic">No programs available at the moment.</p>
            ) : (
              <>
                {programs.slice(0, 6).map((program) => (
                  <div
                    key={program.id}
                    className="snap-start min-w-[285px] max-w-[285px] p-5 bg-[#fcfaf5] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] flex flex-col justify-between hover:bg-white transition"
                  >
                    <div>
                      <h4 className="text-base font-black text-slate-950 leading-snug mb-2">{program.title}</h4>
                      <p className="text-slate-600 text-sm mb-4 line-clamp-3">{program.short_description}</p>
                      <p className="text-[11px] font-extrabold text-blue-700 uppercase tracking-wider">Specialisation</p>
                      <p className="text-sm text-slate-800 font-semibold">{program.specialisation}</p>
                    </div>
                    <a
                      href={program.link}
                      target="_blank"
                      rel="noreferrer"
                      className={`mt-5 inline-flex items-center gap-1 text-blue-700 font-extrabold text-sm hover:text-blue-900 hover:underline ${FOCUS}`}
                    >
                      <span>Learn More</span>
                      <span aria-hidden="true">→</span>
                    </a>
                  </div>
                ))}

                {/* View All Card */}
                <button
                  type="button"
                  onClick={() => navigate('/all-programs')}
                  className={`snap-start min-w-[190px] max-w-[190px] flex flex-col items-center justify-center bg-[#fef3c7] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] cursor-pointer hover:bg-[#fde68a] transition p-4 ${FOCUS}`}
                >
                  <span className="text-2xl font-black text-slate-950 mb-1" aria-hidden="true">→</span>
                  <p className="font-black text-slate-950">View All</p>
                  <p className="text-xs font-semibold text-slate-700 mt-0.5">{programs.length} Programs</p>
                </button>
              </>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};

export default Dashboard;
