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

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2';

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
      <div className="min-h-screen bg-[#f4f8ff] py-12 px-4">
        <div className="max-w-4xl mx-auto rounded-2xl border border-red-200 bg-red-50 p-6 text-red-700 font-medium" role="alert">
          Error: {error}
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-[#f4f8ff] py-12 px-4">
        <div className="max-w-6xl mx-auto bg-white rounded-3xl shadow-sm border border-blue-100/70 p-12 text-center">
          <div className="mx-auto mb-4 h-10 w-10 rounded-full border-4 border-blue-100 border-t-blue-600 animate-spin" aria-hidden="true" />
          <p className="text-sm font-bold text-blue-600" role="status">Loading...</p>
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
  const firstCurrentNum = steps.find((s) => !s.completed && s.unlocked)?.num ?? null;
  const firstName = userProfile?.name?.trim().split(/\s+/)[0] || '';
  const allComplete = completedCount === steps.length;
  const recommendationsReady = step4Done;

  return (
    <div className="min-h-screen bg-[#f4f8ff] py-6 sm:py-8 px-4 sm:px-6">
      <div className="mx-auto w-full max-w-6xl space-y-6">

        {/* Incomplete Profile Alert (TC006.2) */}
        {profileMissing && (
          <div
            className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-amber-900 text-sm sm:text-base shadow-sm"
            role="status"
          >
            Your account does not have a student profile yet.{' '}
            <Link to="/complete-profile" className="font-bold underline hover:text-amber-950">
              Complete your profile
            </Link>{' '}
            to continue.
          </div>
        )}

        {/* Hero Welcome Banner */}
        <section className="relative overflow-hidden rounded-3xl bg-gradient-to-r from-[#172554] via-[#1e3a8a] to-[#312e81] px-6 sm:px-10 py-8 sm:py-10 text-white shadow-[0_14px_40px_rgba(23,37,84,0.18)]">
          {/* Subtle decorative glow */}
          <div
            className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-sky-400/15 blur-3xl"
            aria-hidden="true"
          />
          <div
            className="pointer-events-none absolute right-24 -bottom-20 h-56 w-56 rounded-full bg-indigo-400/20 blur-3xl"
            aria-hidden="true"
          />

          <div className="relative flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
            <div className="max-w-2xl">
              <div className="flex flex-wrap items-center gap-2 mb-4">
                {userRole && ROLE_LABELS[userRole] && (
                  <span className="inline-flex items-center px-3 py-1 rounded-full bg-amber-400/15 border border-amber-300/30 text-amber-200 text-xs font-bold">
                    {ROLE_LABELS[userRole]}
                  </span>
                )}
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/10 border border-white/20 text-blue-100 text-xs font-semibold">
                  {completedCount} of 5 Steps Completed
                  {allComplete ? ' • Pathway Unlocked' : ''}
                </span>
              </div>

              <h1 className="text-2xl sm:text-4xl font-black tracking-tight leading-tight">
                {recommendationsReady
                  ? `Welcome back${firstName ? `, ${firstName}` : ''}! 
                   Your roadmap is ready.`
                  : completedCount > 0
                    ? `Welcome back${firstName ? `, ${firstName}` : ''}! Keep going.`
                    : 'Ready to discover your ?'}
              </h1>
            </div>

            <div className="flex flex-wrap items-center gap-3 shrink-0">
              {recommendationsReady ? (
                <>
                  <button
                    type="button"
                    onClick={() => navigate('/recommendation')}
                    className={`inline-flex items-center px-6 py-3 rounded-full text-sm font-extrabold text-slate-950 bg-amber-400 hover:bg-amber-300 shadow-lg transition cursor-pointer ${FOCUS}`}
                  >
                    View My Recommendations
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate('/ai-assessment')}
                    className={`inline-flex items-center px-5 py-3 rounded-full text-sm font-bold text-white bg-white/10 border border-white/25 hover:bg-white/20 transition cursor-pointer ${FOCUS}`}
                  >
                    Retake Assessment
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={handleStartAssessment}
                  className={`inline-flex items-center gap-2 px-7 py-3.5 rounded-full text-sm sm:text-base font-extrabold text-slate-950 bg-amber-400 hover:bg-amber-300 shadow-lg transition cursor-pointer ${FOCUS}`}
                >
                  <span>Start Assessment</span>
                  <span aria-hidden="true">→</span>
                </button>
              )}
            </div>
          </div>
        </section>

        {/* 5-Step Journey Roadmap */}
        <section className="bg-white rounded-3xl border border-blue-100/70 shadow-sm p-6 sm:p-8">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
            <div>
              <h2 className="text-lg sm:text-xl font-extrabold text-slate-900">
                Your 5-Step Roadmap
              </h2>
          
            </div>

            {/* Overall progress pill */}
            <div className="flex items-center gap-3 self-start sm:self-center bg-slate-50 border border-slate-200/80 rounded-full px-4 py-2 shrink-0">
              <span className="text-xs font-semibold text-slate-500">Overall Progress</span>
              <div
                className="w-20 sm:w-24 h-2 rounded-full bg-slate-200 overflow-hidden"
                role="progressbar"
                aria-valuenow={overallPercent}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-label="Overall journey progress"
              >
                <div
                  className={`h-full rounded-full transition-all duration-300 ${
                    allComplete ? 'bg-emerald-500' : 'bg-blue-600'
                  }`}
                  style={{ width: `${overallPercent}%` }}
                />
              </div>
              <span className={`text-xs font-extrabold ${allComplete ? 'text-emerald-700' : 'text-blue-700'}`}>
                {overallPercent}%
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
            {steps.map((step) => {
              const isCurrent = step.num === firstCurrentNum;
              const isLocked = !step.unlocked && !step.completed;

              const cardStyle = step.completed
                ? 'border-emerald-200 bg-emerald-50/30 hover:border-emerald-300 hover:bg-emerald-50/50'
                : isCurrent
                  ? 'border-blue-300 bg-blue-50/40 ring-2 ring-blue-500/15 hover:border-blue-400'
                  : isLocked
                    ? 'border-slate-200/80 bg-slate-50/70 opacity-75'
                    : 'border-slate-200 bg-white hover:border-blue-200';

              const stepPillStyle = step.completed
                ? 'bg-emerald-100 text-emerald-700'
                : isCurrent
                  ? 'bg-blue-100 text-blue-700'
                  : 'bg-slate-100 text-slate-500';

              const statusBadgeStyle = step.completed
                ? 'bg-emerald-100/80 text-emerald-800'
                : isCurrent
                  ? 'bg-blue-100/80 text-blue-800'
                  : 'bg-slate-100 text-slate-500';

              const actionStyle = step.completed
                ? 'text-emerald-700 hover:text-emerald-800'
                : isCurrent
                  ? 'text-blue-700 hover:text-blue-800'
                  : 'text-slate-400';

              return (
                <div
                  key={step.num}
                  className={`flex flex-col justify-between rounded-2xl border p-4 transition ${cardStyle}`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-3">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-extrabold tracking-wider uppercase ${stepPillStyle}`}>
                        Step {step.num}
                      </span>
                      {step.completed ? (
                        <span
                          className="h-5 w-5 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center text-xs font-bold"
                          aria-label="Completed"
                        >
                          ✓
                        </span>
                      ) : isLocked ? (
                        <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                          Locked
                        </span>
                      ) : (
                        <span className="h-2.5 w-2.5 rounded-full bg-blue-500" aria-label="In progress" />
                      )}
                    </div>

                    <p className={`font-extrabold text-sm leading-tight ${isLocked ? 'text-slate-500' : 'text-slate-900'}`}>
                      {step.title}
                    </p>

                    <span className={`mt-2.5 inline-block max-w-full truncate px-2.5 py-1 rounded-full text-xs font-semibold ${statusBadgeStyle}`}>
                      {step.badge}
                    </span>

                    <p className="mt-2 text-xs text-slate-500 leading-relaxed min-h-[2rem]">
                      {step.subtitle}
                    </p>
                  </div>

                  <div className="mt-3 pt-2.5 border-t border-slate-200/60">
                    {isLocked ? (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-slate-400">
                        Locked
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => navigate(step.path)}
                        className={`w-full flex items-center justify-between text-xs font-bold rounded cursor-pointer transition ${actionStyle} ${FOCUS}`}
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
        <div className="bg-white rounded-3xl border border-blue-100/70 shadow-sm overflow-hidden">
          <StudentAnnouncements />
        </div>

        {/* Programs Offered Section */}
        <section className="bg-white rounded-3xl border border-blue-100/70 shadow-sm p-6 sm:p-8">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2 mb-6">
            <div>
              <h3 className="text-xl sm:text-2xl font-extrabold text-slate-900">Programs Available at UniKL</h3>
              <p className="text-slate-500 text-sm">Explore programs across our 12 campuses</p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/all-programs')}
              className={`self-start sm:self-auto text-sm font-bold text-blue-600 hover:text-blue-700 hover:underline rounded cursor-pointer ${FOCUS}`}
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
                    className="snap-start min-w-[285px] max-w-[285px] p-5 bg-[#f4f8ff] rounded-2xl border border-blue-100 flex flex-col justify-between hover:border-blue-300 hover:shadow-sm transition"
                  >
                    <div>
                      <h4 className="text-base font-extrabold text-slate-900 leading-snug mb-2">{program.title}</h4>
                      <p className="text-slate-600 text-sm mb-4 line-clamp-3">{program.short_description}</p>
                      <p className="text-[11px] font-bold text-blue-600 uppercase tracking-wider">Specialisation</p>
                      <p className="text-sm text-slate-700 font-medium">{program.specialisation}</p>
                    </div>
                    <a
                      href={program.link}
                      target="_blank"
                      rel="noreferrer"
                      className={`mt-5 inline-flex items-center gap-1 text-blue-600 font-bold text-sm hover:text-blue-700 hover:underline rounded ${FOCUS}`}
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
                  className={`snap-start min-w-[190px] max-w-[190px] flex flex-col items-center justify-center bg-white border-2 border-dashed border-blue-200 rounded-2xl cursor-pointer hover:bg-blue-50/70 hover:border-blue-300 transition group p-4 ${FOCUS}`}
                >
                  <div className="w-12 h-12 rounded-full bg-blue-100 flex items-center justify-center mb-3 group-hover:scale-105 transition-transform">
                    <span className="text-blue-600 text-2xl" aria-hidden="true">→</span>
                  </div>
                  <p className="font-bold text-blue-600">View All</p>
                  <p className="text-xs text-slate-500 mt-0.5">{programs.length} Programs</p>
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
