// frontend/src/utils/announcementsApi.test.js — node --test src/utils/announcementsApi.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  DASHBOARD_COUNT, PAGE_SIZE, cleanAnnouncements, fetchAnnouncementPage, fetchPublishedAnnouncements,
} from './announcementsApi.js';

const item = (id, title, publishedAt, body = 'Body text.') => ({ announcement_id: id, title, body, published_at: publishedAt });
const read = (relative) => readFileSync(new URL(relative, import.meta.url), 'utf8');

test('only well-formed announcements are kept, newest first, ties by ID (deterministic)', () => {
  const body = { items: [
    item('b2', 'Older', '2026-12-01T00:00:00Z'), item('a1', 'Newer', '2026-12-10T00:00:00Z'),
    item('c3', '', '2026-12-09T00:00:00Z'), { announcement_id: 'd4', title: 'No body', published_at: null },
    item('z9', 'Same time Z', '2026-12-05T00:00:00Z'), item('m5', 'Same time M', '2026-12-05T00:00:00Z'),
    item('e5', '<b>Not HTML</b>', '2026-12-04T00:00:00Z', '<script>alert(1)</script>'),
  ] };
  const clean = cleanAnnouncements(body);
  assert.deepEqual(clean.map((a) => a.id), ['a1', 'm5', 'z9', 'e5', 'b2']);
  assert.equal(clean[3].body, '<script>alert(1)</script>', 'kept as text; React escapes it');
  assert.deepEqual(cleanAnnouncements(null), []);
  assert.deepEqual(cleanAnnouncements({ items: 'x' }), []);
});

test('pages use offset and limit; total and next offset come from the server', async () => {
  const calls = [];
  const server = async (url) => {
    calls.push(url);
    return { ok: true, json: async () => ({ items: [item('a1', 'Hi', '2026-12-01T00:00:00Z')], total: 12, next_offset: 10 }) };
  };
  const page = await fetchAnnouncementPage('http://localhost:8000', { offset: 0, limit: PAGE_SIZE }, server);
  assert.deepEqual([page.items.map((a) => a.id), page.total, page.nextOffset], [['a1'], 12, 10]);
  assert.equal(calls[0], 'http://localhost:8000/api/announcements?offset=0&limit=10');
  const last = await fetchAnnouncementPage('http://localhost:8000', { offset: 10, limit: 10 },
    async () => ({ ok: true, json: async () => ({ items: [], total: 12, next_offset: null }) }));
  assert.equal(last.nextOffset, null);
  const bogus = await fetchAnnouncementPage('http://localhost:8000', { offset: 10, limit: 10 },
    async () => ({ ok: true, json: async () => ({ items: [], total: 'x', next_offset: 5 }) }));
  assert.deepEqual([bogus.total, bogus.nextOffset], [null, null], 'a malformed page never loops backwards');
  for (const bad of [{ offset: -1 }, { limit: 0 }, { limit: 21 }, { offset: 1.5 }]) {
    await assert.rejects(fetchAnnouncementPage('http://localhost:8000', bad, server));
  }
});

test('the dashboard asks for the three latest; failures are reported, never an empty list', async () => {
  const calls = [];
  const ok = async (url) => { calls.push(url); return { ok: true, json: async () => ({ items: [], total: 0, next_offset: null }) }; };
  assert.deepEqual(await fetchPublishedAnnouncements('http://localhost:8000', ok), []);
  assert.equal(calls[0], `http://localhost:8000/api/announcements?offset=0&limit=${DASHBOARD_COUNT}`);
  assert.equal(DASHBOARD_COUNT, 3);
  await assert.rejects(fetchPublishedAnnouncements('http://localhost:8000', async () => ({ ok: false, status: 503 })));
  await assert.rejects(fetchPublishedAnnouncements(null, ok));
});

test('the dashboard and the Announcements page render text only, with every state', () => {
  const dashboard = read('../pages/user/Dashboard.jsx');
  assert.match(dashboard, /<StudentAnnouncements \/>/);
  const section = read('../components/student/StudentAnnouncements.jsx');
  assert.match(section, /to="\/announcements"/);
  assert.match(section, /View all announcements/);
  const page = read('../pages/user/Announcements.jsx');
  for (const source of [section, page]) {
    assert.doesNotMatch(source, /dangerouslySetInnerHTML|innerHTML/);
    for (const state of ['Loading announcements', 'not available', 'no announcements']) assert.match(source, new RegExp(state, 'i'));
  }
  assert.match(page, /Load more/);
  assert.match(page, /navigate\('\/login'\)/, 'signed-in students only');
  assert.match(page, /whitespace-pre-line|AnnouncementItem/);
});

test('the route and both navigations link to the Announcements page', () => {
  assert.match(read('../App.jsx'), /path="\/announcements" element=\{<Announcements \/>\}/);
  const header = read('../components/Header.jsx');
  assert.equal((header.match(/to="\/announcements"/g) ?? []).length, 2, 'desktop row and mobile menu');
});
