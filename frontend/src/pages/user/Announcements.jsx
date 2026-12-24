// frontend/src/pages/user/Announcements.jsx
//
// Student Announcements page (M5-2): every published announcement, newest first (deterministic), ten at a time with
// "Load more". Signed-in students only (the page redirects to /login, like the other student pages; the API itself
// serves only published announcements). Plain text only; drafts and archived announcements are never served.
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { onAuthStateChanged } from 'firebase/auth';
import { auth } from '../../firebase';
import { API_BASE_URL } from '../../utils/apiClient';
import { PAGE_SIZE, fetchAnnouncementPage } from '../../utils/announcementsApi';
import { AnnouncementItem } from '../../components/student/StudentAnnouncements';

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2';

const Announcements = () => {
  const navigate = useNavigate();
  const [signedIn, setSignedIn] = useState(false);
  const [state, setState] = useState({ status: 'loading', items: [], total: null, nextOffset: null, moreError: false });
  const [loadingMore, setLoadingMore] = useState(false);

  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, (user) => {
      if (!user) navigate('/login');
      else setSignedIn(true);
    });
    return () => unsubscribe();
  }, [navigate]);

  useEffect(() => {
    if (!signedIn) return undefined;
    let cancelled = false;
    fetchAnnouncementPage(API_BASE_URL, { offset: 0, limit: PAGE_SIZE })
      .then((page) => { if (!cancelled) setState({ status: 'ready', ...page, moreError: false }); })
      .catch(() => { if (!cancelled) setState({ status: 'unavailable', items: [], total: null, nextOffset: null, moreError: false }); });
    return () => { cancelled = true; };
  }, [signedIn]);

  const loadMore = async () => {
    if (state.nextOffset === null) return;
    setLoadingMore(true);
    try {
      const page = await fetchAnnouncementPage(API_BASE_URL, { offset: state.nextOffset, limit: PAGE_SIZE });
      setState((current) => {
        const seen = new Set(current.items.map((item) => item.id));
        return { ...current, items: [...current.items, ...page.items.filter((item) => !seen.has(item.id))],
          total: page.total ?? current.total, nextOffset: page.nextOffset, moreError: false };
      });
    } catch {
      setState((current) => ({ ...current, moreError: true }));
    } finally {
      setLoadingMore(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#fcfaf5] py-6 sm:py-10 px-3 sm:px-4">
      <div className="max-w-3xl mx-auto">
        <div className="mb-4 flex items-center">
          <button
            type="button"
            onClick={() => navigate('/dashboard')}
            className={`self-start inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-blue-600 rounded-lg px-2 py-1 -ml-2 transition cursor-pointer ${FOCUS}`}
          >
            <span aria-hidden="true">←</span>
            <span>Back to dashboard</span>
          </button>
        </div>

        <div className="bg-white rounded-3xl shadow-sm p-4 sm:p-6 md:p-10 border border-blue-100/70">
          <h1 className="text-xl sm:text-2xl md:text-3xl font-extrabold text-gray-900">Announcements</h1>
          <p className="text-sm text-gray-500 mt-1 mb-6">News from Route2UniKL, newest first.</p>
          {state.status === 'loading' && <p className="text-sm text-gray-500" role="status">Loading announcements…</p>}
          {state.status === 'unavailable' && (
            <p className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" role="alert">
              Announcements are not available right now. Please try again later.
            </p>
          )}
          {state.status === 'ready' && state.items.length === 0 && (
            <p className="text-sm text-gray-600">There are no announcements at the moment.</p>
          )}
          {state.status === 'ready' && state.items.length > 0 && (
            <>
              <ul className="space-y-3" aria-label="Published announcements">
                {state.items.map((item) => <AnnouncementItem key={item.id} item={item} />)}
              </ul>
              {state.total !== null && (
                <p className="text-xs text-gray-500 mt-4" role="status">Showing {state.items.length} of {state.total}</p>
              )}
              {state.moreError && (
                <p className="text-sm text-amber-900 mt-3" role="alert">More announcements could not be loaded. Please try again.</p>
              )}
              {state.nextOffset !== null && (
                <button type="button" onClick={loadMore} disabled={loadingMore}
                  className={`mt-4 w-full sm:w-auto px-5 py-2.5 rounded-xl border-2 border-blue-600 text-blue-700 bg-white hover:bg-blue-50 font-bold text-sm disabled:opacity-50 ${FOCUS}`}>
                  {loadingMore ? 'Loading…' : 'Load more'}
                </button>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default Announcements;
