// frontend/src/pages/auth/Login.jsx
import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { signInWithEmailAndPassword, signOut } from 'firebase/auth';
import { doc, getDoc } from 'firebase/firestore';
import { auth, db, capabilities } from '../../firebase';
import { hasAdminClaim, ADMIN_HOME, STUDENT_HOME } from '../../utils/adminClaims';
import { ACCOUNT_ACCESS_DENIED_MESSAGE, probeAccountAccess } from '../../utils/accountAccess';
import {
  REGISTRATION_PLANS, REGISTRATION_UNAVAILABLE_MESSAGE, registrationPlan, shouldProbeAccountAccess,
} from '../../utils/environmentCapabilities';

// No registration path in this environment (production since M6-4 P0A): no link to the registration page.
const REGISTRATION_OFFERED = registrationPlan(capabilities) !== REGISTRATION_PLANS.unavailable;

// Reads the `admin` claim from a freshly issued ID token, retrying once so a
// momentary network blip does not fail the login. Throws if both attempts fail.
const CLAIM_CHECK_ATTEMPTS = 2;
const verifyAdminClaim = async (user) => {
  let lastError;
  for (let attempt = 1; attempt <= CLAIM_CHECK_ATTEMPTS; attempt++) {
    try {
      return await hasAdminClaim(user, { forceRefresh: true });
    } catch (err) {
      lastError = err;
    }
  }
  throw lastError;
};

// Map Firebase Auth error codes to user-friendly messages.
// Credential errors share one message so the form does not reveal which emails are registered.
const getLoginErrorMessage = (code) => {
  switch (code) {
    case 'auth/invalid-credential':
    case 'auth/invalid-email':
    case 'auth/wrong-password':
    case 'auth/user-not-found':
      return 'Invalid email or password. Please try again.';
    case 'auth/user-disabled':
      return 'This account has been disabled. Please contact the Route2UniKL administrator.';
    case 'auth/too-many-requests':
      return 'Too many failed login attempts. Please wait a few minutes or reset your password.';
    case 'auth/network-request-failed':
      return 'Network error. Please check your internet connection and try again.';
    default:
      return 'Login failed. Please try again.';
  }
};

const Login = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const submittingRef = useRef(false); // blocks double submits before re-render

  const navigate = useNavigate();

  const handleLogin = async (e) => {
    e.preventDefault();
    if (submittingRef.current) return;
    submittingRef.current = true;
    setLoading(true);
    setError('');

    let user;
    try {
      ({ user } = await signInWithEmailAndPassword(auth, email, password));
    } catch (err) {
      console.error('Login failed:', err?.code || 'unknown error');
      setError(getLoginErrorMessage(err?.code));
      submittingRef.current = false;
      setLoading(false);
      return;
    }

    // Role-based redirect. Admin access comes ONLY from the server-assigned
    // `admin: true` custom claim — never from email or the Firestore `role` field.
    // If the claim cannot be read, do NOT guess a destination: "unknown" must
    // never be treated as "student", or a real admin is silently misrouted.
    let isAdmin;
    try {
      isAdmin = await verifyAdminClaim(user);
    } catch (err) {
      console.error('Could not verify account permissions:', err?.code || 'unknown error');
      await signOut(auth).catch(() => {});
      setError("You signed in, but we couldn't verify your account permissions. Please check your connection and try again.");
      submittingRef.current = false;
      setLoading(false);
      return;
    }

    // Where the login access probe is a capability (local emulators only; M3B-1B-P1-B2B/C, M3D-0B.2 Step 2a):
    // with the experimental account-access guard, a student whose access record is missing or blocked
    // cannot read their own profile. Say so now and sign out, rather than let the student pages fail one by
    // one. Never for administrators. Login only reads; it never creates or changes an access record.
    // Production and staging are unchanged until the guard is deployed there.
    if (shouldProbeAccountAccess(capabilities, isAdmin)) {
      const access = await probeAccountAccess(() => getDoc(doc(db, 'users', user.uid)));
      if (access === 'denied') {
        await signOut(auth).catch(() => {});
        setError(ACCOUNT_ACCESS_DENIED_MESSAGE);
        submittingRef.current = false;
        setLoading(false);
        return;
      }
    }

    const destination = isAdmin ? ADMIN_HOME : STUDENT_HOME;

    alert("Login Successful! Welcome back.");
    navigate(destination, { replace: true });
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
        
          <h2 className="mt-3 text-3xl font-black tracking-tight text-slate-950">Login</h2>
          <p className="mt-1 text-sm text-slate-600">Sign in to continue</p>
        </div>

        {/* Display an error banner if login fails */}
        {error && (
          <div className="mb-4 p-3 bg-red-50 border-2 border-red-700 text-red-800 text-sm font-semibold" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={handleLogin} className="space-y-4">
          {/* Email Input */}
          <div>
            <label htmlFor="login-email" className="block text-xs font-extrabold uppercase tracking-wider text-slate-700 mb-1.5">
              Email Address
            </label>
            <input
              id="login-email"
              type="email"
              required
              autoComplete="email"
              className="w-full px-4 py-3 bg-[#fcfaf5] border-2 border-slate-900 text-slate-900 placeholder:text-slate-400 focus:bg-white focus:border-blue-700 focus:ring-2 focus:ring-blue-600/20 outline-none transition"
              placeholder="example@gmail.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          {/* Password Input */}
          <div>
            <label htmlFor="login-password" className="block text-xs font-extrabold uppercase tracking-wider text-slate-700 mb-1.5">
              Password
            </label>
            <input
              id="login-password"
              type="password"
              required
              autoComplete="current-password"
              className="w-full px-4 py-3 bg-[#fcfaf5] border-2 border-slate-900 text-slate-900 placeholder:text-slate-400 focus:bg-white focus:border-blue-700 focus:ring-2 focus:ring-blue-600/20 outline-none transition"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          {/* Forgot Password Link */}
          <div className="flex justify-end">
            <Link
              to="/forgot-password"
              className="text-sm font-bold text-blue-700 hover:text-blue-900 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2"
            >
              Forgot password?
            </Link>
          </div>

          {/* Submit Button */}
          <button
            type="submit"
            disabled={loading}
            className="w-full py-3.5 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-sm font-extrabold uppercase tracking-wider text-slate-950 hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2"
          >
            {loading ? 'Logging in...' : 'Log In'}
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-slate-200 text-center text-slate-600">
          {REGISTRATION_OFFERED ? (
            <p className="text-sm">
              Don't have an account?{' '}
              <Link to="/register" className="text-blue-700 hover:text-blue-900 hover:underline font-extrabold">
                Register here
              </Link>
            </p>
          ) : (
            <p className="text-sm font-medium" role="status">{REGISTRATION_UNAVAILABLE_MESSAGE}</p>
          )}
        </div>
      </div>
    </div>
  );
};

export default Login;
