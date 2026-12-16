// frontend/src/pages/user/CompleteProfile.jsx
//
// Profile completion (M6-2): a signed-in student account without a profile enters its name and student type. The
// email and account identity come from Firebase Authentication on the server, never from this page.
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { onAuthStateChanged } from 'firebase/auth';
import { auth, capabilities } from '../../firebase';
import { appCheck } from '../../appCheckClient';
import { authFetch } from '../../utils/apiClient';
import { hasAdminClaim } from '../../utils/adminClaims';
import { PROFILE_MESSAGES, STUDENT_TYPES, completeProfile, fetchProfileStatus } from '../../utils/profileCompletionApi';

const CompleteProfile = () => {
  const navigate = useNavigate();
  const [state, setState] = useState('loading');           // loading | form | not_available | unavailable
  const [name, setName] = useState('');
  const [role, setRole] = useState('spm_leaver');
  const [message, setMessage] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      if (!user) { navigate('/login'); return; }
      if (await hasAdminClaim(user).catch(() => false)) { navigate('/admin/dashboard', { replace: true }); return; }
      if (capabilities?.backendRegistration !== true) { setState('not_available'); return; }
      const status = await fetchProfileStatus(authFetch);
      if (status === 'present') navigate('/dashboard', { replace: true });
      else if (status === 'missing') setState('form');
      else setState('unavailable');
    });
    return () => unsubscribe();
  }, [navigate]);

  const submit = async (event) => {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    const result = await completeProfile(authFetch, { name, role }, appCheck);
    setSaving(false);
    setMessage(result.message);
    if (result.ok) navigate('/dashboard', { replace: true });
  };

  return (
    <div className="mx-auto max-w-lg px-4 py-10">
      <h1 className="text-2xl font-bold text-gray-900">Complete your profile</h1>
      {state === 'loading' && <p className="mt-4 text-gray-600">Checking your account…</p>}
      {state === 'not_available' && <p className="mt-4 text-gray-700" role="status">{PROFILE_MESSAGES.notAvailable}</p>}
      {state === 'unavailable' && <p className="mt-4 text-gray-700" role="alert">{PROFILE_MESSAGES.unavailable}</p>}
      {state === 'form' && (
        <form onSubmit={submit} className="mt-6 space-y-5 rounded-xl border border-gray-100 bg-white p-6 shadow">
          <p className="text-sm text-gray-600">
            Your account was created before student profiles were introduced. Tell us your name and student type to
            continue. Your email address stays the one you sign in with.
          </p>
          <div>
            <label htmlFor="profile-name" className="mb-1 block text-sm font-medium text-gray-700">Full name</label>
            <input id="profile-name" type="text" required maxLength={100} value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-lg border border-gray-300 p-3 focus:outline-none focus:ring-2 focus:ring-blue-500" />
          </div>
          <div>
            <label htmlFor="profile-role" className="mb-1 block text-sm font-medium text-gray-700">I am a...</label>
            <select id="profile-role" value={role} onChange={(e) => setRole(e.target.value)}
              className="w-full rounded-lg border border-gray-300 bg-white p-3 focus:outline-none focus:ring-2 focus:ring-blue-500">
              {STUDENT_TYPES.map((type) => <option key={type.value} value={type.value}>{type.label}</option>)}
            </select>
          </div>
          {message && <p className="text-sm text-gray-700" role="alert">{message}</p>}
          <button type="submit" disabled={saving}
            className="w-full rounded-lg bg-blue-600 py-3 font-bold text-white hover:bg-blue-700 disabled:opacity-60">
            {saving ? 'Saving…' : 'Save profile'}
          </button>
        </form>
      )}
    </div>
  );
};

export default CompleteProfile;
