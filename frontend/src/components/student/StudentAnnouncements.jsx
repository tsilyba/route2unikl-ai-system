// frontend/src/components/student/StudentAnnouncements.jsx
//
// The student dashboard's announcement section (M5-2): the three latest published announcements from the public API
// (utils/announcementsApi.js) and a link to the full Announcements page. Text is rendered as text (escaped by React),
// with line breaks preserved.
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { API_BASE_URL } from '../../utils/apiClient';
import { fetchPublishedAnnouncements, formatAnnouncementDate } from '../../utils/announcementsApi';

export const AnnouncementItem = ({ item }) => (
  <li className="rounded-2xl border border-blue-100 bg-blue-50 p-4 min-w-0">
    <p className="font-bold text-gray-900 break-words">{item.title}</p>
    {item.publishedAt && (
      <p className="text-xs text-gray-500 mt-0.5"><time dateTime={item.publishedAt}>{formatAnnouncementDate(item.publishedAt)}</time></p>
    )}
    <p className="text-sm text-gray-700 mt-2 whitespace-pre-line break-words">{item.body}</p>
  </li>
);

const StudentAnnouncements = () => {
  const [state, setState] = useState({ status: 'loading', items: [] });

  useEffect(() => {
    let cancelled = false;
    fetchPublishedAnnouncements(API_BASE_URL)
      .then((items) => { if (!cancelled) setState({ status: 'ready', items }); })
      .catch(() => { if (!cancelled) setState({ status: 'unavailable', items: [] }); });
    return () => { cancelled = true; };
  }, []);

  return (
    <section className="p-6 sm:p-8 border-t border-gray-50" aria-labelledby="announcements-title">
      <div className="flex flex-wrap items-baseline justify-between gap-2 mb-4">
        <h3 id="announcements-title" className="text-xl sm:text-2xl font-bold text-gray-800">Announcements</h3>
        <Link to="/announcements"
          className="text-sm font-bold text-blue-700 hover:underline rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500">
          View all announcements <span aria-hidden="true">→</span>
        </Link>
      </div>
      {state.status === 'loading' && <p className="text-sm text-gray-500" role="status">Loading announcements…</p>}
      {state.status === 'unavailable' && (
        <p className="text-sm text-gray-500" role="status">Announcements are not available right now. Please check again later.</p>
      )}
      {state.status === 'ready' && state.items.length === 0 && (
        <p className="text-sm text-gray-500">There are no announcements at the moment.</p>
      )}
      {state.status === 'ready' && state.items.length > 0 && (
        <ul className="space-y-3">
          {state.items.map((item) => <AnnouncementItem key={item.id} item={item} />)}
        </ul>
      )}
    </section>
  );
};

export default StudentAnnouncements;
