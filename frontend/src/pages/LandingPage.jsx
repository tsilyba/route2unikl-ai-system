import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { auth, capabilities } from '../firebase';
import { onAuthStateChanged } from 'firebase/auth';
import { hasAdminClaim, ADMIN_HOME, STUDENT_HOME } from '../utils/adminClaims';
import { REGISTRATION_PLANS, registrationPlan } from '../utils/environmentCapabilities';
import uniklRobotImg from '../assets/avatars/UniklRobot.png';

// The same rule as the Login page: offer registration only where this environment has a registration path
// (none in production since M6-4 P0A); otherwise the call to action leads to sign-in.
const REGISTRATION_OFFERED = registrationPlan(capabilities) !== REGISTRATION_PLANS.unavailable;

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2';

const ROADMAP_STEPS = [
  {
    id: 1,
    shortTitle: 'Interest',
    tag: 'Step 1 · Discover',
    title: 'Choose Your Interest Clusters',
    desc: 'Pick up to 2 areas you enjoy—such as Computing, Engineering Technology, Maritime, or Allied Health—to focus your pathway.',
    previewEyebrow: 'Interest Selection',
    previewBadge: 'Up to 2 Clusters',
    previewTitle: 'Which fields excite you most?',
    options: [
      { label: 'IT & Computing — Software, AI & Networking', active: true },
      { label: 'Engineering Technology — Robotics & Systems', active: false },
    ],
  },
  {
    id: 2,
    shortTitle: 'Exam Results',
    tag: 'Step 2 · Verify',
    title: 'Enter Your Academic Results',
    desc: 'Add your SPM results or latest Form 4 / Form 5 examination grades so recommendations respect real UniKL entry requirements.',
    previewEyebrow: 'Academic Profile',
    previewBadge: 'SPM & Form 4/5',
    previewTitle: 'Sample grade eligibility summary',
    options: [
      { label: 'Mathematics: A  ·  Bahasa Melayu: A-  ·  English: B+', active: true },
      { label: 'Physics / Science: B+  ·  Checked against programme rules', active: false },
    ],
  },
  {
    id: 3,
    shortTitle: 'Cognitive AI',
    tag: 'Step 3 · Not MBTI',
    title: 'Skill-Aligned Cognitive Assessment',
    desc: 'Scenario-based aptitude questions mapped to real course skills—not generic MBTI personality quizzes.',
    previewEyebrow: 'Scenario Q3 / 12',
    previewBadge: 'Skill-Aligned · Not MBTI',
    previewTitle: '“A campus lab sensor stops sending temperature logs. What is your first debugging step?”',
    options: [
      { label: 'A. Inspect the data packet logs & isolate firmware vs. wiring fault', active: true },
      { label: 'B. Redesign the dashboard layout for better alerts', active: false },
    ],
  },
  {
    id: 4,
    shortTitle: 'Matches',
    tag: 'Step 4 · Ranked',
    title: 'Ranked Programme Matches',
    desc: 'View eligible UniKL Foundation and Diploma programmes matched to both your grades and assessment responses.',
    previewEyebrow: 'Sample Results',
    previewBadge: 'Eligibility Checked',
    previewTitle: 'Your top matching UniKL pathways',
    options: [
      { label: 'Diploma in Information Technology · UniKL MIIT', active: true },
      { label: 'Foundation in Computer Technology · UniKL MIIT', active: false },
    ],
  },
  {
    id: 5,
    shortTitle: 'Prep Plan',
    tag: 'Step 5 · Prepare',
    title: 'Personalised Preparation Plan',
    desc: 'Access curated online learning resources and core subject guides to get a head start before intake.',
    previewEyebrow: 'Study Roadmap',
    previewBadge: 'Curated Resources',
    previewTitle: 'Recommended pre-university topics',
    options: [
      { label: 'Programming Fundamentals & Problem Solving (Online Course)', active: true },
      { label: 'Introductory Mathematics & Logic Prep (Video Series)', active: false },
    ],
  },
];

const LandingPage = () => {
  const navigate = useNavigate();
  const [selectedStep, setSelectedStep] = useState(3);

  // 1. AUTO-REDIRECT LOGGED-IN USERS (admins -> admin area, students -> dashboard)
  useEffect(() => {
    let active = true;
    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      if (!user) return;
      try {
        // Force-refresh: a cached token can be up to 1 hour old and may predate
        // the admin claim being granted, which would misroute an admin.
        const isAdmin = await hasAdminClaim(user, { forceRefresh: true });
        if (active) navigate(isAdmin ? ADMIN_HOME : STUDENT_HOME);
      } catch {
        // Claims unreadable: stay on the landing page rather than guess a role.
      }
    });
    return () => {
      active = false;
      unsubscribe();
    };
  }, [navigate]);

  const activeStep = ROADMAP_STEPS.find((s) => s.id === selectedStep) || ROADMAP_STEPS[2];

  const scrollToHowItWorks = () => {
    const el = document.getElementById('how-it-works');
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <div
      className="min-h-screen bg-[#fcfaf5] text-slate-900 overflow-x-hidden"
      style={{
        backgroundImage: 'radial-gradient(rgba(15, 23, 42, 0.12) 1px, transparent 1px)',
        backgroundSize: '20px 20px',
      }}
    >
      {/* 1. Hero Section */}
      <section className="pt-10 sm:pt-14 pb-16 sm:pb-20 px-4 sm:px-6">
        <div className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          {/* Left Content */}
          <div className="lg:col-span-7">
            <span className="font-pixel-tag inline-flex items-center px-3 py-1.5 bg-blue-50 border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] text-blue-800 text-[10px] sm:text-[11px] font-bold uppercase tracking-wide">
              AI Academic Pathway for SPM Leavers
            </span>

            <h1 className="mt-5 text-4xl sm:text-5xl xl:text-[3.5rem] font-black text-slate-950 leading-[1.08] tracking-tight">
              Find Your Pathway — 
            </h1>

            <p className="mt-5 text-base sm:text-lg text-slate-600 leading-relaxed max-w-xl">
              Route2UniKL combines{' '}
              <span className="font-bold text-slate-900">SPM &amp; exam grade eligibility checking</span> and{' '}
              <span className="font-bold text-slate-900">skill-aligned cognitive assessments</span> to match you with 35 Foundation &amp; Diploma programmes  in UniKL!
            </p>

            {/* Primary & Secondary CTAs */}
            <div className="mt-8 flex flex-col sm:flex-row gap-3.5">
              <button
                type="button"
                onClick={() => navigate('/login')}
                className={`inline-flex items-center justify-center gap-2 px-6 py-3.5 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-sm font-extrabold uppercase tracking-wider text-slate-950 hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition cursor-pointer ${FOCUS}`}
              >
                <span>Start 5-Step Roadmap</span>
                <span aria-hidden="true">→</span>
              </button>
              <button
                type="button"
                onClick={scrollToHowItWorks}
                className={`inline-flex items-center justify-center gap-2 px-6 py-3.5 bg-white border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-sm font-extrabold text-slate-900 hover:bg-[#fef3c7] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition cursor-pointer ${FOCUS}`}
              >
                <span>See How It Works</span>
                <span aria-hidden="true">↓</span>
              </button>
            </div>

            {/* 4 Key Stats / Highlights */}
            <div className="mt-8 grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { title: '35+ Programmes', subtitle: 'Foundation & Diploma' },
                { title: '12 Campuses', subtitle: 'Nationwide Network' },
                { title: 'Skill-Aligned AI', subtitle: 'Not Generic MBTI' },
                { title: 'Grade Eligibility', subtitle: 'Fast Rule Check' },
              ].map((stat) => (
                <div
                  key={stat.title}
                  className="bg-white border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] p-3"
                >
                  <p className="text-xs font-black text-slate-950 leading-snug">{stat.title}</p>
                  <p className="mt-1 text-xs text-slate-600 leading-snug">{stat.subtitle}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Right Showcase Robot */}
          <div className="lg:col-span-5 flex justify-center">
            <img
              src={uniklRobotImg}
              alt="Route2UniKL Robot Mascot"
              className="w-full max-w-[340px] sm:max-w-[380px] h-auto drop-shadow-xl animate-float"
            />
          </div>
        </div>
      </section>

      {/* 2. Interactive 5-Step Roadmap Preview */}
      <section id="how-it-works" className="py-14 sm:py-16 px-4 sm:px-6 scroll-mt-6">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-8 sm:mb-10">
            <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-[#fef3c7] border border-slate-900 text-slate-900 text-[11px] font-bold uppercase tracking-wide">
              How It Works
            </span>
            <h2 className="mt-3 text-3xl sm:text-4xl font-black tracking-tight text-slate-950">
              Your 5-Step Roadmap to UniKL
            </h2>
            <p className="mt-2 text-sm sm:text-base text-slate-600 max-w-2xl mx-auto">
              Click any step below to preview how Route2UniKL guides you from exam grades to your personalised preparation plan.
            </p>
          </div>

          {/* Step Selector Tabs */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mb-4" role="tablist" aria-label="Preview roadmap steps">
            {ROADMAP_STEPS.map((step) => {
              const active = step.id === selectedStep;
              return (
                <button
                  key={step.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setSelectedStep(step.id)}
                  className={`text-left p-3.5 sm:p-4 border-2 border-slate-900 transition cursor-pointer ${FOCUS} ${
                    active
                      ? 'bg-[#1e3a8a] text-white shadow-[3px_3px_0_#f5b935]'
                      : 'bg-white text-slate-900 shadow-[3px_3px_0_#0f172a] hover:bg-[#fef3c7]'
                  }`}
                >
                  <span
                    className={`block text-[10px] font-extrabold uppercase tracking-wider ${
                      active ? 'text-[#fde68a]' : 'text-slate-500'
                    }`}
                  >
                    Step {step.id}
                  </span>
                  <span className="mt-1 block text-sm sm:text-base font-black leading-tight">
                    {step.shortTitle}
                  </span>
                </button>
              );
            })}
          </div>

          {/* Preview Panel */}
          <div
            role="tabpanel"
            className="bg-white border-2 border-slate-900 shadow-[5px_5px_0_#0f172a] p-6 sm:p-8"
          >
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-center">
              <div className="lg:col-span-5">
                <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-blue-50 border border-slate-900 text-blue-800 text-[10px] font-bold uppercase tracking-wide">
                  {activeStep.tag}
                </span>
                <h3 className="mt-4 text-2xl font-black text-slate-950 leading-tight">
                  {activeStep.title}
                </h3>
                <p className="mt-2.5 text-sm sm:text-base text-slate-600 leading-relaxed">
                  {activeStep.desc}
                </p>
              </div>

              <div className="lg:col-span-7 bg-[#fcfaf5] border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-5 sm:p-6">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                  <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                    {activeStep.previewEyebrow}
                  </span>
                  <span className="px-2.5 py-0.5 bg-[#fef3c7] border border-slate-900 text-[10px] font-extrabold uppercase tracking-wider text-slate-900">
                    {activeStep.previewBadge}
                  </span>
                </div>

                <p className="text-base sm:text-lg font-extrabold text-slate-950 leading-snug mb-4">
                  {activeStep.previewTitle}
                </p>

                <div className="space-y-2.5">
                  {activeStep.options.map((opt) => (
                    <div
                      key={opt.label}
                      className={`px-4 py-3 border-2 text-xs sm:text-sm font-semibold ${
                        opt.active
                          ? 'bg-blue-50 border-slate-900 text-slate-950'
                          : 'bg-white border-slate-300 text-slate-600'
                      }`}
                    >
                      {opt.label}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 3. Closing CTA Banner */}
      <section className="py-12 sm:py-16 px-4 sm:px-6">
        <div className="max-w-5xl mx-auto bg-[#1e3a8a] border-2 border-slate-900 shadow-[6px_6px_0_#f5b935] px-6 sm:px-10 py-10 sm:py-12 flex flex-col md:flex-row md:items-center md:justify-between gap-6">
          <div className="max-w-xl">
            <p className="font-pixel-tag text-[11px] font-bold uppercase tracking-wider text-[#f5b935]">
              Start Your Journey Today
            </p>
            <h2 className="mt-2 text-3xl sm:text-4xl font-black tracking-tight text-white leading-tight">
              Ready to unlock your UniKL roadmap?
            </h2>
            <p className="mt-2.5 text-sm sm:text-base text-blue-100 leading-relaxed">
              Join Form 4, Form 5, and SPM Leavers discovering their exact UniKL Foundation &amp; Diploma fit in under 5 minutes.
            </p>
          </div>

          <button
            type="button"
            onClick={() => navigate(REGISTRATION_OFFERED ? '/register' : '/login')}
            className={`self-start md:self-center shrink-0 px-7 py-3.5 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-sm font-extrabold uppercase tracking-wider text-slate-950 hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition cursor-pointer ${FOCUS}`}
          >
            {REGISTRATION_OFFERED ? 'Create Free Account' : 'Sign In'}
          </button>
        </div>
      </section>

      <style dangerouslySetInnerHTML={{ __html: `
        @keyframes float {
          0%, 100% { transform: translateY(0px); }
          50% { transform: translateY(-14px); }
        }
        .animate-float {
          animation: float 3.2s ease-in-out infinite;
        }
      `}} />
    </div>
  );
};

export default LandingPage;
