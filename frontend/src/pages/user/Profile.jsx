import { useState, useEffect } from 'react';
import { auth, db, capabilities } from '../../firebase';
import { doc, getDoc, updateDoc } from 'firebase/firestore';
import { useNavigate } from 'react-router-dom';
import { EmailAuthProvider, reauthenticateWithCredential, signOut } from 'firebase/auth';
import { authFetch } from '../../utils/apiClient';
import { SELF_DELETE_TEXT, describeReauthError, requestOwnAccountDeletion } from '../../utils/selfDeletion';
import { canRequestSelfDeletion } from '../../utils/environmentCapabilities';
import { saveProfileEdits } from '../../utils/profileEdit';
import { emailVerificationBadge, emailVerificationState } from '../../utils/emailVerification';
import avatarCatalog from '../../assets/avatars/avatars.json';
import aviatorImg from '../../assets/avatars/aviator.jpeg';
import digitalCreatorImg from '../../assets/avatars/digital_creator.jpeg';
import engineerImg from '../../assets/avatars/engineer.jpeg';
import futureMedicImg from '../../assets/avatars/future_medic.jpeg';
import labScientistImg from '../../assets/avatars/lab_scientist.jpeg';
import marinerImg from '../../assets/avatars/mariner.jpeg';
import strategistImg from '../../assets/avatars/strategist.jpeg';
import techBuilderImg from '../../assets/avatars/tech_builder.jpeg';

// Student self-deletion is offered and attempted only where it is a capability (local emulators only;
// M3D-0B.2 Step 2a). Everywhere else the page explains that it is not available yet.
const SELF_DELETION_AVAILABLE = canRequestSelfDeletion(capabilities);

const EMPTY_PROFILE = { name: '', email: '', role: '' };

const AVATAR_IMAGES = {
  aviator: aviatorImg,
  digital_creator: digitalCreatorImg,
  engineer: engineerImg,
  future_medic: futureMedicImg,
  lab_scientist: labScientistImg,
  mariner: marinerImg,
  strategist: strategistImg,
  tech_builder: techBuilderImg,
};

const AVATARS = avatarCatalog
  .filter((entry) => AVATAR_IMAGES[entry.id])
  .map((entry) => ({ ...entry, src: AVATAR_IMAGES[entry.id] }));

const avatarStorageKey = (uid) => `route2unikl:avatar:${uid}`;

const readSavedAvatarId = (uid) => {
  if (!uid) return '';
  try {
    const value = window.localStorage.getItem(avatarStorageKey(uid)) || '';
    return AVATAR_IMAGES[value] ? value : '';
  } catch {
    return '';
  }
};

const writeSavedAvatarId = (uid, avatarId) => {
  if (!uid) return;
  try {
    if (avatarId && AVATAR_IMAGES[avatarId]) {
      window.localStorage.setItem(avatarStorageKey(uid), avatarId);
    } else {
      window.localStorage.removeItem(avatarStorageKey(uid));
    }
  } catch {
    // Ignore storage errors (e.g. private browsing restrictions).
  }
};

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2';

const Profile = () => {
  const [userData, setUserData] = useState(EMPTY_PROFILE);
  // The profile as read when the page opened (or last saved): the save sends only the owned fields that differ from it.
  const [loadedProfile, setLoadedProfile] = useState(EMPTY_PROFILE);
  const [activeTab, setActiveTab] = useState('details'); // 'persona' | 'details'
  const [savedAvatarId, setSavedAvatarId] = useState('');
  const [carouselIndex, setCarouselIndex] = useState(0);
  const [savingName, setSavingName] = useState(false);
  const [saveFeedback, setSaveFeedback] = useState(null);
  const [loading, setLoading] = useState(true);
  // Account deletion (M3C): a protected backend workflow, local emulators only for now.
  const [showDelete, setShowDelete] = useState(false);
  const [password, setPassword] = useState('');
  const [deleting, setDeleting] = useState(false);
  const [deleteFeedback, setDeleteFeedback] = useState(null);
  const navigate = useNavigate();
  const user = auth.currentUser;

  // roles label
  const roleLabels = {
    spm_leaver: "SPM Leaver",
    form_4_5: "Upper Secondary Student",
  };

  // READ: Fetch user data from Firestore
  useEffect(() => {
    const fetchUserData = async () => {
      if (user) {
        const docRef = doc(db, "users", user.uid);
        const docSnap = await getDoc(docRef);

        if (docSnap.exists()) {
          setUserData(docSnap.data());
          setLoadedProfile(docSnap.data());
        }
        const storedAvatarId = readSavedAvatarId(user.uid);
        setSavedAvatarId(storedAvatarId);
        const idx = AVATARS.findIndex((item) => item.id === storedAvatarId);
        setCarouselIndex(idx >= 0 ? idx : 1);
        setLoading(false);
      }
    };
    fetchUserData();
  }, [user]);

  // UPDATE (M6-4 DATA-01): only the edited name is written, never the document read when the page opened, so journey
  // progress and every other field changed elsewhere in the meantime are preserved.
  const handleUpdate = async (e) => {
    e.preventDefault();
    if (!user || savingName) return;
    setSavingName(true);
    setSaveFeedback(null);
    try {
      const written = await saveProfileEdits({ db, doc, updateDoc }, user.uid, loadedProfile, userData);
      setLoadedProfile({ ...loadedProfile, ...written });
      alert(Object.keys(written).length ? "Profile updated successfully! ✨" : "No changes to save.");
      setSaveFeedback({
        tone: 'success',
        text: Object.keys(written).length ? 'Profile updated successfully!' : 'No changes to save.',
      });
    } catch (error) {
      console.error("Error updating profile:", error);
      setSaveFeedback({
        tone: 'error',
        text: 'Could not save changes. Please try again.',
      });
    } finally {
      setSavingName(false);
    }
  };

  const handleSelectAvatar = () => {
    const chosen = AVATARS[carouselIndex];
    if (!chosen || !user) return;
    writeSavedAvatarId(user.uid, chosen.id);
    setSavedAvatarId(chosen.id);
    setActiveTab('details');
  };

  const handlePrevAvatar = () => {
    setCarouselIndex((current) => (current - 1 + AVATARS.length) % AVATARS.length);
  };

  const handleNextAvatar = () => {
    setCarouselIndex((current) => (current + 1) % AVATARS.length);
  };

  // DELETE (M3C): the browser never deletes documents or the Auth account itself. The student confirms their
  // password (the server requires a recent sign-in), the backend runs the protected deletion
  // (POST /api/account/delete, local emulators only), and the browser signs out only after the server
  // reports the deletion complete. A failure never leaves a partial browser-side deletion.
  const handleDeleteAccount = async (e) => {
    // First: where self-deletion is not a capability, stop before re-authentication or any request.
    if (!canRequestSelfDeletion(capabilities)) {
      e?.preventDefault?.();
      return;
    }
    e.preventDefault();
    if (!user || deleting || !password) return;
    setDeleting(true);
    setDeleteFeedback(null);
    try {
      await reauthenticateWithCredential(user, EmailAuthProvider.credential(user.email, password));
      await user.getIdToken(true); // a token carrying the new sign-in time
    } catch (error) {
      setPassword('');
      setDeleteFeedback(describeReauthError(error));
      setDeleting(false);
      return;
    }
    setPassword('');
    const outcome = await requestOwnAccountDeletion({ uid: user.uid, authFetch });
    if (!outcome.ok) {
      setDeleteFeedback(outcome);
      setDeleting(false);
      return;
    }
    try {
      await signOut(auth);
    } catch {
      setDeleteFeedback({ tone: 'warning', title: outcome.title, message: SELF_DELETE_TEXT.signOutFailed });
      setDeleting(false);
      return;
    }
    navigate('/login', { replace: true });
  };

  const cancelDelete = () => {
    setShowDelete(false);
    setPassword('');
    setDeleteFeedback(null);
  };

  const feedbackClass = {
    success: 'bg-green-50 border-green-200 text-green-800',
    warning: 'bg-amber-50 border-amber-200 text-amber-800',
    error: 'bg-red-50 border-red-200 text-red-700',
  };

  const displayName = userData.name?.trim() || user?.email || 'Student';
  // Only what Firebase Authentication reports (User.emailVerified); no badge while it is unknown.
  const emailBadge = emailVerificationBadge(emailVerificationState(user));
  const initials = displayName
    .split(/[\s@._-]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('') || 'S';
  const roleLabel = userData.role ? (roleLabels[userData.role] ?? 'Student') : 'N/A';
  const savedAvatar = savedAvatarId ? AVATARS.find((item) => item.id === savedAvatarId) : null;
  const focusedAvatar = AVATARS[carouselIndex] || AVATARS[0];
  const isFocusedCurrent = focusedAvatar && savedAvatarId === focusedAvatar.id;
  const nameDirty = userData.name !== loadedProfile.name;
  const chosenInterests = Array.isArray(userData.chosenInterests) ? userData.chosenInterests.filter(Boolean) : [];

  if (loading) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] py-12 px-4">
        <div className="max-w-4xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-10 text-center">
          <div className="mx-auto mb-4 h-9 w-9 rounded-full border-4 border-slate-200 border-t-blue-700 animate-spin" aria-hidden="true" />
          <p className="text-sm font-bold text-slate-700" role="status">Loading Profile...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#fcfaf5] pb-14 text-slate-900">
      {/* Top bar with back link */}
      <div className="max-w-5xl mx-auto px-4 sm:px-6 pt-5 pb-4 flex items-center">
        <button
          type="button"
          onClick={() => navigate('/dashboard')}
          className={`self-start inline-flex items-center gap-1.5 text-sm font-bold text-slate-700 hover:text-blue-700 px-2 py-1 -ml-2 transition cursor-pointer ${FOCUS}`}
        >
          <span aria-hidden="true">←</span>
          <span>Back to dashboard</span>
        </button>
      </div>

      {activeTab === 'persona' ? (
        /* ---------------- TAB 1: AVATAR PERSONA PICKER ---------------- */
        <section
          aria-label="Avatar Persona Picker"
          className="max-w-4xl mx-auto px-4 sm:px-6 pt-2 pb-8 text-center"
        >
          <div className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] px-6 sm:px-10 py-8 sm:py-10">
            <p className="font-pixel-tag inline-flex items-center px-3 py-1 bg-[#fef3c7] border border-slate-900 text-slate-900 text-[11px] font-bold uppercase tracking-wide">
              Edit Your Avatar
            </p>
            <h1 className="mt-3 text-3xl sm:text-4xl font-black tracking-tight text-slate-950">
              Which Persona Are You?
            </h1>

            {/* Main Avatar Carousel */}
            <div className="mt-8 flex items-center justify-center gap-4 sm:gap-10">
              <button
                type="button"
                onClick={handlePrevAvatar}
                aria-label="Previous avatar"
                className={`h-11 w-11 bg-white border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] flex items-center justify-center text-slate-900 hover:bg-[#fef3c7] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[1px_1px_0_#0f172a] transition cursor-pointer ${FOCUS}`}
              >
                <svg className="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="15 18 9 12 15 6" />
                </svg>
              </button>

              <div className="relative flex flex-col items-center">
                <div className="relative h-48 w-48 sm:h-56 sm:w-56 border-4 border-slate-900 shadow-[5px_5px_0_#1e3a8a] bg-[#fcfaf5] overflow-hidden">
                  <img
                    src={focusedAvatar.src}
                    alt={focusedAvatar.label}
                    className="h-full w-full object-cover"
                  />
                </div>
                {isFocusedCurrent && (
                  <span className="-mt-3.5 relative z-10 inline-flex items-center gap-1.5 px-3 py-1 bg-slate-950 text-white border border-slate-900 text-xs font-bold">
                    <span aria-hidden="true">✓</span> Current Avatar
                  </span>
                )}
              </div>

              <button
                type="button"
                onClick={handleNextAvatar}
                aria-label="Next avatar"
                className={`h-11 w-11 bg-white border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] flex items-center justify-center text-slate-900 hover:bg-[#fef3c7] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[1px_1px_0_#0f172a] transition cursor-pointer ${FOCUS}`}
              >
                <svg className="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="9 18 15 12 9 6" />
                </svg>
              </button>
            </div>

            {/* Persona Badge & Description */}
            <div className="mt-5 flex flex-col items-center">
              <span className="inline-flex items-center px-3.5 py-1 bg-blue-50 border-2 border-slate-900 text-blue-800 text-xs sm:text-sm font-extrabold uppercase tracking-wider">
                {focusedAvatar.label}
              </span>
              <p className="mt-3 max-w-md text-sm sm:text-base text-slate-600 leading-relaxed">
                {focusedAvatar.description}
              </p>
            </div>

            {/* Thumbnail Strip */}
            <div
              className="mt-8 flex flex-wrap items-start justify-center gap-3 sm:gap-4"
              role="group"
              aria-label="Select a persona"
            >
              {AVATARS.map((avatar, idx) => {
                const selected = idx === carouselIndex;
                return (
                  <button
                    key={avatar.id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => setCarouselIndex(idx)}
                    className={`flex flex-col items-center gap-2 group cursor-pointer p-1 transition ${FOCUS}`}
                  >
                    <span
                      className={`h-16 w-16 sm:h-[68px] sm:w-[68px] overflow-hidden border-2 transition-all bg-white ${
                        selected
                          ? 'border-blue-700 shadow-[3px_3px_0_#1e3a8a] -translate-y-0.5'
                          : 'border-slate-900 opacity-85 group-hover:opacity-100 group-hover:shadow-[2px_2px_0_#0f172a]'
                      }`}
                    >
                      <img
                        src={avatar.src}
                        alt=""
                        className="h-full w-full object-cover"
                      />
                    </span>
                    <span className={`text-xs transition ${selected ? 'text-blue-700 font-extrabold' : 'text-slate-600 font-semibold group-hover:text-slate-900'}`}>
                      {avatar.shortLabel}
                    </span>
                  </button>
                );
              })}
            </div>

            {/* Primary Select Button */}
            <div className="mt-9 flex flex-col items-center gap-4">
              <button
                type="button"
                onClick={handleSelectAvatar}
                className={`w-full max-w-xs sm:max-w-sm py-3.5 px-8 text-base font-extrabold text-slate-950 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition cursor-pointer ${FOCUS}`}
              >
                Select Avatar
              </button>

              <button
                type="button"
                onClick={() => setActiveTab('details')}
                className={`inline-flex items-center gap-1 text-sm font-extrabold text-blue-700 hover:text-blue-900 hover:underline px-2 py-1 transition cursor-pointer ${FOCUS}`}
              >
                <span>Edit your profile details</span>
                <span aria-hidden="true">›</span>
              </button>

              <p className="text-xs text-slate-500 max-w-sm">
                Avatar preview is saved in this browser only until <code className="font-mono">avatarId</code> is enabled in Firestore rules.
              </p>
            </div>
          </div>
        </section>
      ) : (
        /* ---------------- TAB 2: PROFILE DETAILS ---------------- */
        <section
          aria-label="Profile Details"
          className="max-w-5xl mx-auto px-4 sm:px-6 space-y-6"
        >
          {/* Profile Hero Card */}
          <div className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-6 sm:p-8">
            <div className="flex flex-col sm:flex-row sm:items-center gap-6">
              <div className="relative self-start shrink-0">
                <div className="h-24 w-24 sm:h-28 sm:w-28 border-2 border-slate-900 shadow-[3px_3px_0_#1e3a8a] bg-blue-50 overflow-hidden">
                  {savedAvatar ? (
                    <img
                      src={savedAvatar.src}
                      alt={`${savedAvatar.label} avatar`}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div
                      className="h-full w-full flex items-center justify-center text-3xl font-black text-blue-800"
                      aria-hidden="true"
                    >
                      {initials}
                    </div>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => setActiveTab('persona')}
                  aria-label="Change avatar"
                  className={`absolute -bottom-2 -right-2 h-8 w-8 bg-[#f5b935] text-slate-950 border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] flex items-center justify-center hover:bg-[#facc15] transition cursor-pointer ${FOCUS}`}
                >
                  <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" />
                    <circle cx="12" cy="13" r="4" />
                  </svg>
                </button>
              </div>

              <div className="flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h1 className="text-2xl sm:text-3xl font-black tracking-tight text-slate-950 break-words">
                    {userData.name || 'My Profile'}
                  </h1>
                  {savedAvatar && (
                    <span className="font-pixel-tag inline-flex items-center px-2.5 py-0.5 bg-blue-50 border border-slate-900 text-blue-800 text-[11px] font-bold uppercase">
                      {savedAvatar.label}
                    </span>
                  )}
                </div>
                <p className="mt-1.5 text-sm text-slate-600 font-medium break-all">
                  {user.email} <span aria-hidden="true" className="mx-1">·</span> {roleLabel}
                </p>
              </div>

              <button
                type="button"
                onClick={() => setActiveTab('persona')}
                className={`self-start sm:self-center shrink-0 px-5 py-2.5 text-sm font-extrabold text-slate-900 bg-white border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] hover:bg-[#fef3c7] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition cursor-pointer ${FOCUS}`}
              >
                Change Avatar
              </button>
            </div>
          </div>

          {/* Personal & Academic Info Card */}
          <form
            onSubmit={handleUpdate}
            className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-6 sm:p-8"
          >
            <div className="mb-6">
              <h2 className="text-lg font-black text-slate-950">Personal &amp; Academic Info</h2>
              <p className="text-sm text-slate-600">Basic student details used to personalize your UniKL program roadmap.</p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div>
                <label htmlFor="profile-name" className="block text-xs font-extrabold text-slate-700 uppercase tracking-wider mb-2">
                  Full Name
                </label>
                <input
                  id="profile-name"
                  type="text"
                  className="w-full px-4 py-3 bg-[#fcfaf5] border-2 border-slate-900 text-slate-900 font-semibold focus:bg-white focus:border-blue-700 focus:ring-2 focus:ring-blue-600/20 outline-none transition"
                  value={userData.name}
                  onChange={(e) => {
                    setUserData({ ...userData, name: e.target.value });
                    if (saveFeedback) setSaveFeedback(null);
                  }}
                />
              </div>

              <div>
                <label htmlFor="profile-email" className="block text-xs font-extrabold text-slate-700 uppercase tracking-wider mb-2">
                  Email Address
                </label>
                <div className="flex items-center gap-2 w-full px-4 py-2.5 bg-slate-100 border-2 border-slate-300">
                  <input
                    id="profile-email"
                    type="text"
                    disabled
                    className="flex-1 min-w-0 bg-transparent text-slate-600 text-sm sm:text-base font-medium outline-none cursor-not-allowed"
                    value={user.email}
                  />
                  {emailBadge?.tone === 'verified' && (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 bg-emerald-50 border border-emerald-700 text-emerald-800 text-xs font-extrabold shrink-0">
                      <span aria-hidden="true">✓</span> {emailBadge.label}
                    </span>
                  )}
                  {emailBadge?.tone === 'unverified' && (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 bg-amber-50 border border-amber-700 text-amber-900 text-xs font-extrabold shrink-0">
                      {emailBadge.label}
                    </span>
                  )}
                </div>
              </div>

              <div className="md:col-span-2">
                <label htmlFor="profile-role" className="block text-xs font-extrabold text-slate-700 uppercase tracking-wider mb-2">
                  Current Education Level
                </label>
                <input
                  id="profile-role"
                  type="text"
                  disabled
                  className="w-full px-4 py-3 bg-slate-100 border-2 border-slate-300 text-slate-700 font-semibold outline-none cursor-not-allowed"
                  value={roleLabel}
                />
              </div>
            </div>

            {saveFeedback && (
              <div role="status" className={`mt-5 p-3 border-2 text-sm font-bold ${feedbackClass[saveFeedback.tone] ?? feedbackClass.success}`}>
                {saveFeedback.text}
              </div>
            )}

            <div className="mt-6 flex flex-col-reverse sm:flex-row sm:items-center sm:justify-end gap-3">
              {nameDirty && (
                <button
                  type="button"
                  onClick={() => {
                    setUserData(loadedProfile);
                    setSaveFeedback(null);
                  }}
                  className={`w-full sm:w-auto px-5 py-2.5 text-sm font-extrabold text-slate-900 bg-white border-2 border-slate-900 hover:bg-[#fcfaf5] transition cursor-pointer ${FOCUS}`}
                >
                  Cancel
                </button>
              )}
              <button
                type="submit"
                disabled={savingName || !nameDirty}
                className={`w-full sm:w-auto px-7 py-2.5 text-sm font-extrabold text-slate-950 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] hover:bg-[#facc15] disabled:opacity-50 disabled:cursor-not-allowed transition cursor-pointer ${FOCUS}`}
              >
                {savingName ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </form>

          {/* Academic & Skill Interests (read-only from Firestore chosenInterests) */}
          {chosenInterests.length > 0 && (
            <div className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-6 sm:p-8">
              <div className="mb-5">
                <h2 className="text-lg font-black text-slate-950">Academic &amp; Skill Interests</h2>
                <p className="text-sm text-slate-600">Your saved interest domains from your assessment journey.</p>
              </div>
              <div className="flex flex-wrap gap-2.5">
                {chosenInterests.map((interest) => (
                  <span
                    key={interest}
                    className="inline-flex items-center gap-1.5 px-4 py-2 bg-[#1e3a8a] border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] text-white text-sm font-bold"
                  >
                    <span aria-hidden="true">✓</span>
                    <span>{interest}</span>
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Account Access / Danger Zone */}
          <div className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-6 sm:p-8">
            <h2 className="text-base font-black text-slate-950">Account Access</h2>
            {!SELF_DELETION_AVAILABLE ? (
              <p className="text-sm text-slate-600 mt-1.5">{SELF_DELETE_TEXT.productionUnavailable}</p>
            ) : !showDelete ? (
              <div className="mt-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <p className="text-sm text-slate-600">Permanently delete your account and associated Route2UniKL data.</p>
                <button
                  type="button"
                  onClick={() => setShowDelete(true)}
                  className="self-start sm:self-center shrink-0 px-4 py-2 text-sm font-extrabold text-red-700 bg-white border-2 border-red-700 shadow-[2px_2px_0_#b91c1c] hover:bg-red-50 transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500 focus-visible:ring-offset-2"
                >
                  Delete Account
                </button>
              </div>
            ) : (
              <form onSubmit={handleDeleteAccount} className="mt-3 space-y-4 max-w-md">
                <p className="text-sm font-bold text-red-800 bg-red-50 border-2 border-red-700 p-3">
                  {SELF_DELETE_TEXT.warning}
                </p>
                <div>
                  <label htmlFor="delete-password" className="block text-xs font-extrabold text-slate-700 uppercase tracking-wider mb-2">
                    {SELF_DELETE_TEXT.passwordLabel}
                  </label>
                  <input
                    id="delete-password"
                    type="password"
                    autoComplete="current-password"
                    value={password}
                    disabled={deleting}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full px-4 py-3 bg-[#fcfaf5] border-2 border-slate-900 focus:bg-white focus:border-red-700 focus:ring-2 focus:ring-red-500/20 outline-none transition"
                  />
                </div>
                {deleteFeedback && (
                  <div role="alert" className={`p-3 border-2 text-sm ${feedbackClass[deleteFeedback.tone] ?? feedbackClass.error}`}>
                    <p className="font-bold">{deleteFeedback.title}</p>
                    <p>{deleteFeedback.message}</p>
                  </div>
                )}
                <div className="flex flex-wrap gap-3">
                  <button
                    type="submit"
                    disabled={deleting || !password}
                    className="px-5 py-2.5 text-sm font-extrabold text-white bg-red-700 border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] hover:bg-red-800 disabled:opacity-50 disabled:cursor-not-allowed transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500 focus-visible:ring-offset-2"
                  >
                    {deleting ? SELF_DELETE_TEXT.pendingLabel : SELF_DELETE_TEXT.confirmLabel}
                  </button>
                  <button
                    type="button"
                    onClick={cancelDelete}
                    disabled={deleting}
                    className={`px-5 py-2.5 text-sm font-extrabold text-slate-900 bg-white border-2 border-slate-900 hover:bg-[#fcfaf5] disabled:opacity-50 transition cursor-pointer ${FOCUS}`}
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}
          </div>
        </section>
      )}
    </div>
  );
};

export default Profile;