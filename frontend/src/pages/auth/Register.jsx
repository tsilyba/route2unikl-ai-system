//frontend/src/pages/auth/Register.jsx
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { createUserWithEmailAndPassword } from 'firebase/auth';
import { doc, setDoc } from 'firebase/firestore';
import { auth, db, capabilities } from '../../firebase';
import { appCheck } from '../../appCheckClient';
import { API_BASE_URL } from '../../utils/apiClient';
import { passwordValidationMessage, registerThroughBackend, registerWithPlan } from '../../utils/registrationApi';
import {
  REGISTRATION_PLANS,
  REGISTRATION_UNAVAILABLE_MESSAGE,
  registrationPlan,
} from '../../utils/environmentCapabilities';

// One registration path per environment (M3D-0B.2 Step 2a): 'backend' (local emulators: the trusted
// backend creates the account, the student profile and the account-access record), 'browser' (production,
// unchanged until backend registration is approved there) or 'unavailable' (staging, or Firebase not
// available). There is no fallback from one path to another.
const REGISTRATION_PLAN = registrationPlan(capabilities);
const REGISTRATION_UNAVAILABLE = REGISTRATION_PLAN === REGISTRATION_PLANS.unavailable;

// The only places a registration can reach Firebase or the backend; registerWithPlan calls them only for
// the matching plan.
const REGISTRATION_DEPENDENCIES = Object.freeze({
  registerThroughBackend: (form) => registerThroughBackend(API_BASE_URL, form, undefined, appCheck),
  createBrowserAccount: async (email, password) => (await createUserWithEmailAndPassword(auth, email, password)).user,
  writeBrowserProfile: (uid, profile) => setDoc(doc(db, 'users', uid), profile),
});

const Register = () => {
  //state variables!
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState(''); // New field added
  const [role, setRole] = useState('spm_leaver');
  const [error, setError] = useState('');
  
  const navigate = useNavigate();

  const handleRegister = async (e) => {
    e.preventDefault();
    setError('');

    // Fail closed before anything else: no validation, no Firebase call and no request when registration
    // is not available in this environment (the submit button is disabled too).
    if (REGISTRATION_UNAVAILABLE) {
      setError(REGISTRATION_UNAVAILABLE_MESSAGE);
      return;
    }

// basic validation to check if password and confirm password match
    if (password !== confirmPassword) {
      setError('Passwords do not match. Please try again.');
      return; 
    }

    // Both registration paths: 6 to 128 characters and no hidden control characters (such as TAB or a
    // line break), checked before any request. The password is never trimmed or otherwise changed.
    const passwordProblem = passwordValidationMessage(password);
    if (passwordProblem) {
      setError(passwordProblem);
      return;
    }

    // Exactly the path of this environment's plan (see REGISTRATION_PLAN above).
    const result = await registerWithPlan(REGISTRATION_PLAN, { name, email, password, role }, REGISTRATION_DEPENDENCIES);
    if (!result.ok) {
      if (result.error) {
        console.error("Error during registration:", result.error);
      }
      setError(result.message);
      return;
    }
    alert(result.message);
    navigate('/login');
  };

  return (
    <div
      className="flex items-center justify-center min-h-[calc(100vh-8rem)] bg-[#fcfaf5] px-4 py-12 text-slate-900"
      style={{
        backgroundImage: 'radial-gradient(rgba(15, 23, 42, 0.12) 1px, transparent 1px)',
        backgroundSize: '20px 20px',
      }}
    >
      <div className="p-6 sm:p-8 bg-white border-2 border-slate-900 shadow-[6px_6px_0_#0f172a] w-full max-w-md">
        <div className="text-center mb-6">
          <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-[#fef3c7] border border-slate-900 text-slate-900 text-[11px] font-bold uppercase tracking-wide">
            New Student Account
          </span>
          <h2 className="mt-3 text-3xl font-black tracking-tight text-slate-950">Sign Up</h2>
          <p className="mt-1 text-sm text-slate-600">Create your account to start</p>
        </div>

        {REGISTRATION_UNAVAILABLE && (
          <div role="status" className="mb-4 p-3 bg-[#fef3c7] border-2 border-slate-900 text-slate-900 text-sm font-semibold">
            {REGISTRATION_UNAVAILABLE_MESSAGE}
          </div>
        )}

        {error && (
          <div role="alert" className="mb-4 p-3 bg-red-50 border-2 border-red-700 text-red-800 text-sm font-semibold">
            {error}
          </div>
        )}

        <form onSubmit={handleRegister} className="space-y-4">
          <div>
            <label htmlFor="register-name" className="block text-xs font-extrabold uppercase tracking-wider text-slate-700 mb-1.5">
              Full Name
            </label>
            <input
              id="register-name"
              type="text"
              required
              autoComplete="name"
              className="w-full px-4 py-3 bg-[#fcfaf5] border-2 border-slate-900 text-slate-900 placeholder:text-slate-400 focus:bg-white focus:border-blue-700 focus:ring-2 focus:ring-blue-600/20 outline-none transition"
              placeholder="e.g., Ali Bin Abu"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>

          <div>
            <label htmlFor="register-email" className="block text-xs font-extrabold uppercase tracking-wider text-slate-700 mb-1.5">
              Email Address
            </label>
            <input
              id="register-email"
              type="email"
              required
              autoComplete="email"
              className="w-full px-4 py-3 bg-[#fcfaf5] border-2 border-slate-900 text-slate-900 placeholder:text-slate-400 focus:bg-white focus:border-blue-700 focus:ring-2 focus:ring-blue-600/20 outline-none transition"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div>
            <label htmlFor="register-password" className="block text-xs font-extrabold uppercase tracking-wider text-slate-700 mb-1.5">
              Password
            </label>
            <input
              id="register-password"
              type="password"
              required
              autoComplete="new-password"
              className="w-full px-4 py-3 bg-[#fcfaf5] border-2 border-slate-900 text-slate-900 placeholder:text-slate-400 focus:bg-white focus:border-blue-700 focus:ring-2 focus:ring-blue-600/20 outline-none transition"
              placeholder="Minimum 6 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          {/* Confirm Password Input Field */}
          <div>
            <label htmlFor="register-confirm-password" className="block text-xs font-extrabold uppercase tracking-wider text-slate-700 mb-1.5">
              Confirm Password
            </label>
            <input
              id="register-confirm-password"
              type="password"
              required
              autoComplete="new-password"
              className="w-full px-4 py-3 bg-[#fcfaf5] border-2 border-slate-900 text-slate-900 placeholder:text-slate-400 focus:bg-white focus:border-blue-700 focus:ring-2 focus:ring-blue-600/20 outline-none transition"
              placeholder="Re-enter your password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
            />
          </div>

          <div>
            <label htmlFor="register-role" className="block text-xs font-extrabold uppercase tracking-wider text-slate-700 mb-1.5">
              I am a...
            </label>
            <select
              id="register-role"
              className="w-full px-4 py-3 bg-[#fcfaf5] border-2 border-slate-900 text-slate-900 font-semibold focus:bg-white focus:border-blue-700 focus:ring-2 focus:ring-blue-600/20 outline-none transition cursor-pointer"
              value={role}
              onChange={(e) => setRole(e.target.value)}
            >
              <option value="spm_leaver">SPM Leaver</option>
              <option value="form_4_5">Form 4 / Form 5 Student</option>
            </select>
          </div>

          <button
            type="submit"
            disabled={REGISTRATION_UNAVAILABLE}
            className="w-full py-3.5 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-sm font-extrabold uppercase tracking-wider text-slate-950 hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2"
          >
            Create Account
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-slate-200 text-center text-slate-600">
          <p className="text-sm">
            Already have an account?{' '}
            <Link to="/login" className="text-blue-700 hover:text-blue-900 hover:underline font-extrabold">
              Log in here
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

export default Register;
