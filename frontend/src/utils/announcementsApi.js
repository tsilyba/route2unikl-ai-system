// frontend/src/utils/announcementsApi.js
//
// Student-facing announcements (M5-2). Reuses the existing public endpoint GET /api/announcements
// (backend routes/admin_system.py public_router), which returns ONLY published announcements: drafts and archived
// announcements are never sent by the server, and this module adds no other source. The announcement data model has
// no audience or scheduling fields, so every published announcement is for every student.
//
// Pages: ?offset=&limit= (limit 1-20); the response carries `total` and `next_offset` (null on the last page). Order:
// newest first, ties by announcement ID (deterministic, the same as the server).
//
// Values are kept as plain text (React renders them escaped); no HTML is ever interpreted.

export const DASHBOARD_COUNT = 3;
export const PAGE_SIZE = 10;
export const MAX_PAGE_SIZE = 20;

const isText = (value, max) => typeof value === 'string' && value.trim() !== '' && value.length <= max;
const time = (iso) => (iso ? Date.parse(iso) || 0 : 0);

/** Keeps only well-formed announcements: newest first, ties by ID. */
export const cleanAnnouncements = (body) => {
  const items = Array.isArray(body?.items) ? body.items : [];
  return items
    .filter((item) => item && isText(item.announcement_id, 100) && isText(item.title, 200) && isText(item.body, 5000))
    .map((item) => ({
      id: item.announcement_id,
      title: item.title.trim(),
      body: item.body.trim(),
      publishedAt: typeof item.published_at === 'string' && !Number.isNaN(Date.parse(item.published_at))
        ? item.published_at : null,
    }))
    .sort((a, b) => time(b.publishedAt) - time(a.publishedAt) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
};

/** One page of published announcements: { items, total, nextOffset }, or an Error (never an empty list in place of a
 * failure). */
export const fetchAnnouncementPage = async (apiBaseUrl, { offset = 0, limit = PAGE_SIZE } = {}, fetchImpl = fetch) => {
  if (typeof apiBaseUrl !== 'string' || apiBaseUrl === '') throw new Error('The backend address is not configured.');
  if (!Number.isInteger(offset) || offset < 0 || !Number.isInteger(limit) || limit < 1 || limit > MAX_PAGE_SIZE) {
    throw new Error('Invalid announcement page.');
  }
  const response = await fetchImpl(`${apiBaseUrl}/api/announcements?offset=${offset}&limit=${limit}`,
    { headers: { Accept: 'application/json' } });
  if (!response.ok) throw new Error(`Announcements are unavailable (HTTP ${response.status}).`);
  const body = await response.json();
  return {
    items: cleanAnnouncements(body),
    total: Number.isInteger(body?.total) && body.total >= 0 ? body.total : null,
    nextOffset: Number.isInteger(body?.next_offset) && body.next_offset > offset ? body.next_offset : null,
  };
};

/** The latest published announcements for the dashboard. */
export const fetchPublishedAnnouncements = async (apiBaseUrl, fetchImpl = fetch) =>
  (await fetchAnnouncementPage(apiBaseUrl, { offset: 0, limit: DASHBOARD_COUNT }, fetchImpl)).items;

export const formatAnnouncementDate = (iso) => (iso
  ? new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : null);
