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
    <div className="min-h-screen bg-[#fcfaf5] py-6 sm:py-10 px-4 sm:px-6 text-slate-900">
      <div className="max-w-3xl mx-auto">
        <div className="mb-4 flex items-center">
          <button
            type="button"
            onClick={() => navigate('/dashboard')}
            className={`self-start inline-flex items-center gap-1.5 text-sm font-bold text-slate-700 hover:text-blue-700 px-2 py-1 -ml-2 transition cursor-pointer ${FOCUS}`}
          >
            <span aria-hidden="true">←</span>
            <span>Back to dashboard</span>
          </button>
        </div>

        <div className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-5 sm:p-8">
          <div className="mb-3">
            <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-blue-50 border border-slate-900 text-blue-800 text-[11px] font-bold uppercase tracking-wide">
              Updates
            </span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-black tracking-tight text-slate-950">Announcements</h1>
          <p className="text-sm text-slate-600 mt-1 mb-6">News from Route2UniKL, newest first.</p>
          {state.status === 'loading' && <p className="text-sm font-semibold text-slate-600" role="status">Loading announcements…</p>}
          {state.status === 'unavailable' && (
            <p className="border-2 border-slate-900 bg-[#fef3c7] p-4 text-sm font-semibold text-slate-900" role="alert">
              Announcements are not available right now. Please try again later.
            </p>
          )}
          {state.status === 'ready' && state.items.length === 0 && (
            <div className="border-2 border-dashed border-slate-300 bg-[#fcfaf5] p-6 text-center">
              <p className="text-sm font-semibold text-slate-600">There are no announcements at the moment.</p>
            </div>
          )}
          {state.status === 'ready' && state.items.length > 0 && (
            <>
              <ul className="space-y-3" aria-label="Published announcements">
                {state.items.map((item) => <AnnouncementItem key={item.id} item={item} />)}
              </ul>
              {state.total !== null && (
                <p className="text-xs font-semibold text-slate-500 mt-4" role="status">Showing {state.items.length} of {state.total}</p>
              )}
              {state.moreError && (
                <p className="text-sm font-semibold text-amber-900 mt-3" role="alert">More announcements could not be loaded. Please try again.</p>
              )}
              {state.nextOffset !== null && (
                <button type="button" onClick={loadMore} disabled={loadingMore}
                  className={`mt-5 w-full sm:w-auto px-5 py-2.5 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-slate-950 hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] font-extrabold text-sm disabled:opacity-50 transition cursor-pointer ${FOCUS}`}>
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
