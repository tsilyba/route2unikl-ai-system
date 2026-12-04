// frontend/src/pages/admin/AdminResources.jsx
//
// M6 — Preparatory Resources (Admin Batch 2): every preparation resource across programmes (GET /api/admin/resources)
// with search, filters and cross-programme checks (links shared between programmes, active programmes without
// resources). Editing or removing a resource reuses the programme resource endpoint (PUT .../resources): the page
// reads the programme's current version and list first and refuses to overwrite a resource that changed meanwhile.
// Links are never fetched.
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { StatusBadge } from '../../components/admin/ProgrammeBadges';
import { ExternalLink } from '../../components/admin/AdminUi';
import { fetchAdminProgramme, fetchAdminProgrammes, fetchResourcesOverview, updateProgrammeResources } from '../../utils/adminProgrammesApi';
import {
  checkReason,
  checkResources,
  describeProgrammeRequestError,
  describeWriteError,
  programmeDetailPath,
  trimResources,
} from '../../utils/adminProgrammes';
import { LoadingBlock, RequestErrorPanel } from './AdminUsers';
import { ErrorList, ReasonField } from './AdminProgrammeDetail';

const control = 'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm';
const FIELDS = ['title', 'platform', 'subject', 'link'];
const same = (a, b) => FIELDS.every((name) => a?.[name] === b?.[name]);

const RowEditor = ({ item, mode, onDone, onCancel }) => {
  const [form, setForm] = useState({ title: item.title, platform: item.platform, subject: item.subject, link: item.link });
  const [reason, setReason] = useState('');
  const [errors, setErrors] = useState([]);
  const [pending, setPending] = useState(false);

  const save = async (event) => {
    event.preventDefault();
    if (checkReason(reason)) return setErrors([checkReason(reason)]);
    setPending(true);
    try {
      const detail = await fetchAdminProgramme(item.program_id);
      const list = detail.program.preparatory_guideline;
      if (mode !== 'add' && !same(list[item.index], item)) {
        setErrors(['This resource was changed meanwhile. Refresh the list and try again. Nothing was saved.']);
        return undefined;
      }
      const next = mode === 'remove' ? list.filter((_, i) => i !== item.index)
        : mode === 'add' ? [...list, form]
          : list.map((resource, i) => (i === item.index ? form : resource));
      const problems = checkResources(next);
      if (problems.length) {
        setErrors(problems);
        return undefined;
      }
      await updateProgrammeResources(item.program_id, detail.version, reason, trimResources(next));
      onDone(mode === 'remove' ? 'Resource removed' : mode === 'add' ? 'Resource added' : 'Resource saved');
    } catch (error) {
      const info = describeWriteError(error);
      setErrors([info.title, info.message, ...info.reasons]);
    } finally {
      setPending(false);
    }
    return undefined;
  };

  return (
    <form onSubmit={save} className="space-y-3 bg-slate-50 p-3">
      {mode !== 'remove' && (
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {FIELDS.map((name) => (
            <label key={name} className="text-xs font-medium capitalize text-slate-600">{name}
              <input value={form[name]} disabled={pending} onChange={(e) => setForm({ ...form, [name]: e.target.value })}
                className={`mt-1 w-full ${control}`} />
            </label>
          ))}
        </div>
      )}
      {mode === 'remove' && <p className="text-sm text-red-800">Remove “{item.title}” from {item.program_title}?</p>}
      <ReasonField id={`resource-reason-${item.program_id}-${item.index}`} value={reason} onChange={setReason} disabled={pending} />
      <ErrorList errors={errors} />
      <div className="flex gap-2">
        <button type="submit" disabled={pending} className="rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-bold text-white disabled:opacity-50 cursor-pointer">
          {pending ? 'Saving…' : mode === 'remove' ? 'Remove resource' : mode === 'add' ? 'Add resource' : 'Save resource'}
        </button>
        <button type="button" disabled={pending} onClick={onCancel} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold cursor-pointer">Cancel</button>
      </div>
    </form>
  );
};

const PAGE_SIZE = 20;
const titleKey = (title) => title.trim().replace(/\s+/g, ' ').toLowerCase();

// Choose a programme, then add a resource through the same validated programme-resource endpoint.
const AddResource = ({ onDone, onCancel }) => {
  const [programId, setProgramId] = useState('');
  const [programmes, setProgrammes] = useState(null);
  useEffect(() => {
    let active = true;
    fetchAdminProgrammes('?status=active')                       // every active programme, with or without resources
      .then((data) => { if (active) setProgrammes(data.items); })
      .catch(() => { if (active) setProgrammes([]); });
    return () => { active = false; };
  }, []);
  if (programmes === null) return <p className="text-sm text-slate-600">Loading programmes…</p>;
  const programme = programmes.find((p) => p.program_id === programId);
  return (
    <section className="space-y-3 rounded-2xl border border-blue-200 bg-white p-4 shadow-sm">
      <h3 className="text-sm font-bold text-slate-900">Add a resource</h3>
      <label className="block text-xs font-semibold text-slate-600">Programme
        <select value={programId} onChange={(e) => setProgramId(e.target.value)} className={`mt-1 block w-full ${control}`}>
          <option value="">Choose a programme…</option>
          {programmes.map((p) => <option key={p.program_id} value={p.program_id}>{p.title}</option>)}
        </select>
      </label>
      {programme ? (
        <RowEditor key={programId} mode="add" onDone={onDone} onCancel={onCancel}
          item={{ program_id: programme.program_id, program_title: programme.title, index: null, title: '', platform: '', subject: '', link: '' }} />
      ) : (
        <button type="button" onClick={onCancel} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold cursor-pointer">Cancel</button>
      )}
    </section>
  );
};

const AdminResources = () => {
  const [reload, setReload] = useState(0);
  const [state, setState] = useState({ key: null, data: null, error: null });
  const [filters, setFiltersState] = useState({ search: '', subject: '', platform: '', programme: '', flag: '', includeArchived: false });
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(null);           // { key, mode }
  const [adding, setAdding] = useState(false);
  const [feedback, setFeedback] = useState(null);
  const setFilters = (next) => { setFiltersState(next); setPage(1); };

  useEffect(() => {
    let active = true;
    fetchResourcesOverview()
      .then((data) => { if (active) setState({ key: reload, data, error: null }); })
      .catch((error) => { if (active) setState({ key: reload, data: null, error }); });
    return () => { active = false; };
  }, [reload]);

  if (state.key !== reload) return <LoadingBlock label="Loading resources…" />;
  if (state.error) return <RequestErrorPanel error={state.error} describe={describeProgrammeRequestError} onRetry={() => setReload((n) => n + 1)} />;

  const { data } = state;
  const writable = data.writes_enabled === true;
  // Same title with different links anywhere in the catalogue: possibly an accidental duplicate (shown, never changed).
  const linksByTitle = new Map();
  for (const item of data.items) {
    const key = titleKey(item.title);
    linksByTitle.set(key, new Set([...(linksByTitle.get(key) ?? []), item.link]));
  }
  const possibleDuplicate = (item) => (linksByTitle.get(titleKey(item.title))?.size ?? 0) > 1;
  const programmes = [...new Map(data.items.map((i) => [i.program_id, { program_id: i.program_id, title: i.program_title,
    status: i.program_status }])).values()].sort((a, b) => a.title.localeCompare(b.title));
  const needle = filters.search.trim().toLowerCase();
  const items = data.items.filter((item) => (filters.includeArchived || item.program_status === 'active')
    && (!needle || `${item.title} ${item.subject} ${item.platform} ${item.program_title} ${item.link}`.toLowerCase().includes(needle))
    && (!filters.subject || item.subject === filters.subject)
    && (!filters.platform || item.platform === filters.platform)
    && (!filters.programme || item.program_id === filters.programme)
    && (filters.flag !== 'shared' || item.shared_with.length > 0)
    && (filters.flag !== 'duplicate' || possibleDuplicate(item)));
  const pages = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
  const current = Math.min(page, pages);
  const shown = items.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);
  const done = (title) => {
    setOpen(null);
    setAdding(false);
    setFeedback(title);
    setReload((n) => n + 1);
  };
  const tiles = [['Resources', data.count], ['Links shared by several programmes', data.shared_links],
    ['Active programmes without resources', data.programmes_without_resources.length], ['Platforms', Object.keys(data.platforms).length]];

  return (
    <div className="space-y-5">
      <section className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <h2 className="text-lg font-bold text-slate-900">Preparatory resources</h2>
          <p className="text-sm text-slate-600">All preparation resources across programmes. Changes are saved to the programme and recorded in its change history (local development setup only). Students' preparation page still uses its own copy of the catalogue, so changes are not yet visible to students.</p>
        </div>
        {writable && !adding && (
          <button type="button" onClick={() => { setFeedback(null); setAdding(true); }}
            className="shrink-0 rounded-lg bg-blue-600 px-4 py-2 text-sm font-bold text-white hover:bg-blue-700 cursor-pointer">Add resource</button>
        )}
      </section>
      {adding && <AddResource onDone={done} onCancel={() => setAdding(false)} />}
      <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {tiles.map(([label, value]) => (
          <div key={label} className="min-w-0 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
            <p className="text-xs font-medium leading-snug text-slate-600">{label}</p>
            <p className="text-2xl font-bold text-slate-900">{value}</p>
          </div>
        ))}
      </section>
      {data.programmes_without_resources.length > 0 && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          {data.programmes_without_resources.length} active programme{data.programmes_without_resources.length === 1 ? ' has' : 's have'} no resources.
        </p>
      )}
      {feedback && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">{feedback}.</p>}
      <section className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-3">
        <label className="text-xs font-semibold text-slate-600 sm:col-span-2 lg:col-span-3">Search
          <input type="search" placeholder="Title, subject, platform, programme or link" value={filters.search}
            onChange={(e) => setFilters({ ...filters, search: e.target.value })} className={`mt-1 block w-full ${control}`} />
        </label>
        <label className="min-w-0 text-xs font-semibold text-slate-600">Programme
          <select value={filters.programme} onChange={(e) => setFilters({ ...filters, programme: e.target.value })} className={`mt-1 block w-full ${control}`}>
            <option value="">All programmes</option>{programmes.map((p) => <option key={p.program_id} value={p.program_id}>{p.title}</option>)}
          </select>
        </label>
        <label className="min-w-0 text-xs font-semibold text-slate-600">Subject
          <select value={filters.subject} onChange={(e) => setFilters({ ...filters, subject: e.target.value })} className={`mt-1 block w-full ${control}`}>
            <option value="">All subjects</option>{Object.keys(data.subjects).map((s) => <option key={s} value={s}>{s} ({data.subjects[s]})</option>)}
          </select>
        </label>
        <label className="min-w-0 text-xs font-semibold text-slate-600">Platform
          <select value={filters.platform} onChange={(e) => setFilters({ ...filters, platform: e.target.value })} className={`mt-1 block w-full ${control}`}>
            <option value="">All platforms</option>{Object.keys(data.platforms).map((s) => <option key={s} value={s}>{s} ({data.platforms[s]})</option>)}
          </select>
        </label>
        <label className="min-w-0 text-xs font-semibold text-slate-600">Show
          <select value={filters.flag} onChange={(e) => setFilters({ ...filters, flag: e.target.value })} className={`mt-1 block w-full ${control}`}>
            <option value="">All resources</option>
            <option value="shared">Shared by several programmes</option>
            <option value="duplicate">Possible duplicates (same title, different link)</option>
          </select>
        </label>
        <label className="inline-flex items-center gap-2 self-end text-sm"><input type="checkbox" checked={filters.includeArchived}
          onChange={(e) => setFilters({ ...filters, includeArchived: e.target.checked })} />Include archived programmes</label>
      </section>
      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <p className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700">
          {items.length} resource{items.length === 1 ? '' : 's'}{pages > 1 ? ` · page ${current} of ${pages}` : ''}
        </p>
        <ul className="divide-y divide-slate-100">
          {shown.map((item) => {
            const key = `${item.program_id}#${item.index}`;
            return (
              <li key={key}>
                <div className="flex flex-col gap-2 px-4 py-3 text-sm sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 space-y-0.5">
                    <p className="font-semibold text-slate-900">{item.title}</p>
                    <p className="text-slate-600">{item.subject} · {item.platform}</p>
                    <ExternalLink href={item.link}>Open resource</ExternalLink>
                    <p className="text-xs text-slate-500">
                      <Link to={programmeDetailPath(item.program_id)} className="hover:underline">{item.program_title}</Link>{' '}
                      <StatusBadge status={item.program_status} />
                    </p>
                    <p className="flex flex-wrap gap-2 text-xs">
                      {item.shared_with.length > 0 && <span className="rounded-full bg-blue-50 px-2 py-0.5 text-blue-800">Shared: also used by {item.shared_with.length} other programme{item.shared_with.length === 1 ? '' : 's'}</span>}
                      {possibleDuplicate(item) && <span className="rounded-full bg-amber-50 px-2 py-0.5 text-amber-800">Possible duplicate: same title, different link</span>}
                    </p>
                  </div>
                  {writable && open?.key !== key && (
                    <div className="flex shrink-0 gap-2">
                      <button type="button" onClick={() => { setFeedback(null); setOpen({ key, mode: 'edit' }); }} className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold cursor-pointer">Edit</button>
                      <button type="button" onClick={() => { setFeedback(null); setOpen({ key, mode: 'remove' }); }} className="rounded-lg border border-red-300 px-3 py-1 text-xs font-semibold text-red-700 cursor-pointer">Remove</button>
                    </div>
                  )}
                </div>
                {open?.key === key && <RowEditor item={item} mode={open.mode} onDone={done} onCancel={() => setOpen(null)} />}
              </li>
            );
          })}
        </ul>
        {pages > 1 && (
          <nav aria-label="Resource pages" className="flex items-center justify-between gap-3 border-t border-slate-200 px-4 py-3">
            <button type="button" disabled={current <= 1} onClick={() => setPage(current - 1)} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold disabled:opacity-50 cursor-pointer">Previous</button>
            <span className="text-sm text-slate-600">Page {current} of {pages}</span>
            <button type="button" disabled={current >= pages} onClick={() => setPage(current + 1)} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold disabled:opacity-50 cursor-pointer">Next</button>
          </nav>
        )}
      </section>
    </div>
  );
};

export default AdminResources;
