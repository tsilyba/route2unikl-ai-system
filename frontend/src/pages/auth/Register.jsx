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
    <div className="flex items-center justify-center min-h-screen bg-gray-50">
      <div className="p-8 bg-white rounded-xl shadow-lg w-full max-w-md border border-gray-100">
        <h2 className="text-3xl font-bold mb-6 text-center text-blue-600">Join Route2MIIT</h2>
        
        {REGISTRATION_UNAVAILABLE && (
          <div role="status" className="mb-4 p-3 bg-gray-100 text-gray-700 rounded-md text-sm">{REGISTRATION_UNAVAILABLE_MESSAGE}</div>
        )}

        {error && <div className="mb-4 p-3 bg-red-100 text-red-700 rounded-md text-sm">{error}</div>}

        <form onSubmit={handleRegister} className="space-y-5">
          
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Full Name</label>
            <input 
              type="text" 
              required
              className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
              placeholder="e.g., Ali Bin Abu"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Email Address</label>
            <input 
              type="email" 
              required
              className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
            <input 
              type="password" 
              required
              className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
              placeholder="Minimum 6 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          {/* Confirm Password Input Field */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Confirm Password</label>
            <input 
              type="password" 
              required
              className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
              placeholder="Re-enter your password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">I am a...</label>
            <select 
              className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none bg-white"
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
            className="w-full bg-blue-600 text-white font-bold py-3 rounded-lg hover:bg-blue-700 transition duration-300 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Create Account
          </button>
        </form>
        
        <div className="mt-6 text-center text-gray-600">
          <p className="text-sm">
            Already have an account?{' '}
            <Link to="/login" className="text-blue-600 hover:underline font-semibold">
              Log in here
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

export default Register;
