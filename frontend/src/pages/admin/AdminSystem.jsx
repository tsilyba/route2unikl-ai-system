// frontend/src/pages/admin/AdminSystem.jsx
//
// M7 — System Information (Admin Batch 2): the backend's Firebase mode and write capability, reference-data versions
// and feature states (GET /api/admin/system/info), and announcements: create, edit, publish, unpublish, archive and
// restore (where the server allows admin changes; nothing is deleted). Published announcements are served by
// GET /api/announcements and shown to signed-in students on the dashboard (latest three) and the Announcements page.
import { useEffect, useState } from 'react';
import { Badge } from '../../components/admin/ProgrammeBadges';
import {
  changeAnnouncementStatus,
  createAnnouncement,
  fetchAnnouncements,
  fetchSystemInfo,
  updateAnnouncement,
} from '../../utils/adminProgrammesApi';
import { describeProgrammeRequestError, describeWriteError, formatDateTime } from '../../utils/adminProgrammes';
import { LoadingBlock, RequestErrorPanel } from './AdminUsers';
import { ErrorList, Field, Section } from './AdminProgrammeDetail';
import { TechnicalDetails } from '../../components/admin/AdminUi';
import { backendModeLabel, featureState, formatIntake, humanise } from '../../utils/adminLabels';

const control = 'mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm';
const button = 'rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50 cursor-pointer';
const STATUS_TONES = { draft: 'info', published: 'success', archived: 'neutral' };
const ACTIONS = { draft: ['publish', 'archive'], published: ['unpublish', 'archive'], archived: ['restore'] };
const ACTION_LABELS = { publish: 'Publish', unpublish: 'Unpublish', archive: 'Archive', restore: 'Restore to draft' };

const AnnouncementForm = ({ initial, pending, onSubmit, onCancel, submitLabel }) => {
  const [title, setTitle] = useState(initial?.title ?? '');
  const [body, setBody] = useState(initial?.body ?? '');
  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(title, body); }} className="space-y-3">
      <label className="block text-sm font-medium text-slate-700">Title (3–120 characters)
        <input value={title} maxLength={120} disabled={pending} onChange={(e) => setTitle(e.target.value)} className={control} />
      </label>
      <label className="block text-sm font-medium text-slate-700">Message (plain text, up to 2,000 characters)
        <textarea rows={4} value={body} maxLength={2000} disabled={pending} onChange={(e) => setBody(e.target.value)} className={control} />
      </label>
      <div className="flex gap-2">
        <button type="submit" disabled={pending} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-bold text-white disabled:opacity-50 cursor-pointer">{pending ? 'Saving…' : submitLabel}</button>
        {onCancel && <button type="button" disabled={pending} onClick={onCancel} className={button}>Cancel</button>}
      </div>
    </form>
  );
};

const Announcements = () => {
  const [reload, setReload] = useState(0);
  const [state, setState] = useState({ key: null, data: null, error: null });
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState(null);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState(null);

  useEffect(() => {
    let active = true;
    fetchAnnouncements()
      .then((data) => { if (active) setState({ key: reload, data, error: null }); })
      .catch((error) => { if (active) setState({ key: reload, data: null, error }); });
    return () => { active = false; };
  }, [reload]);

  const run = async (label, call) => {
    setPending(true);
    setMessage(null);
    try {
      await call();
      setMessage({ ok: true, lines: [label] });
      setCreating(false);
      setEditing(null);
      setReload((n) => n + 1);
    } catch (error) {
      const info = describeWriteError(error);
      setMessage({ ok: false, lines: [info.title, info.message, ...info.reasons] });
    } finally {
      setPending(false);
    }
  };

  if (state.key !== reload) return <p className="text-sm text-slate-600">Loading announcements…</p>;
  if (state.error) return <RequestErrorPanel error={state.error} describe={describeProgrammeRequestError} onRetry={() => setReload((n) => n + 1)} />;
  const { items, writes_enabled: writable } = state.data;

  return (
    <div className="space-y-4">
      {message && (message.ok
        ? <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">{message.lines[0]}.</p>
        : <ErrorList errors={message.lines.filter(Boolean)} />)}
      {writable && !creating && <button type="button" className={button} onClick={() => setCreating(true)}>New announcement</button>}
      {!writable && <p className="text-sm text-slate-600">Read-only: this server does not allow announcement changes. They can be made on the local development setup or an approved staging setup.</p>}
      {creating && (
        <div className="rounded-xl border border-blue-200 p-4">
          <AnnouncementForm pending={pending} submitLabel="Save as draft" onCancel={() => setCreating(false)}
            onSubmit={(title, body) => run('Announcement saved as a draft', () => createAnnouncement(title, body))} />
        </div>
      )}
      {items.length === 0 ? <p className="text-sm text-slate-600">No announcements.</p> : (
        <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
          {items.map((item) => (
            <li key={item.announcement_id} className="space-y-2 p-4 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <p className="font-semibold text-slate-900">{item.title}</p>
                <Badge tone={STATUS_TONES[item.status]}>{humanise(item.status)}</Badge>
                <span className="text-xs text-slate-500">updated {formatDateTime(item.updated_at)}{item.published_at ? ` · published ${formatDateTime(item.published_at)}` : ''}</span>
              </div>
              {editing === item.announcement_id ? (
                <AnnouncementForm initial={item} pending={pending} submitLabel="Save changes" onCancel={() => setEditing(null)}
                  onSubmit={(title, body) => run('Announcement saved', () => updateAnnouncement(item.announcement_id, item.version, title, body))} />
              ) : (
                <p className="whitespace-pre-line text-slate-700">{item.body}</p>
              )}
              {writable && editing !== item.announcement_id && (
                <div className="flex flex-wrap gap-2">
                  {item.status !== 'archived' && <button type="button" className={button} disabled={pending} onClick={() => setEditing(item.announcement_id)}>Edit</button>}
                  {ACTIONS[item.status].map((action) => (
                    <button key={action} type="button" className={button} disabled={pending}
                      onClick={() => run(`${ACTION_LABELS[action]}: done`, () => changeAnnouncementStatus(item.announcement_id, item.version, action))}>
                      {ACTION_LABELS[action]}
                    </button>
                  ))}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

const AdminSystem = () => {
  const [reload, setReload] = useState(0);
  const [state, setState] = useState({ key: null, info: null, error: null });

  useEffect(() => {
    let active = true;
    fetchSystemInfo()
      .then((info) => { if (active) setState({ key: reload, info, error: null }); })
      .catch((error) => { if (active) setState({ key: reload, info: null, error }); });
    return () => { active = false; };
  }, [reload]);

  if (state.key !== reload) return <LoadingBlock label="Loading system information…" />;
  if (state.error) return <RequestErrorPanel error={state.error} describe={describeProgrammeRequestError} onRetry={() => setReload((n) => n + 1)} />;
  const { info } = state;
  const data = info.reference_data;

  return (
    <div className="space-y-6">
      <Section id="system-status-title" title="System configuration"
        description="How this backend is running and which reference data it uses.">
        <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Environment">{backendModeLabel(info.backend_firebase_mode)}</Field>
          <Field label="Admin changes">{info.admin_writes_enabled ? 'Can be saved (local development setup)' : 'Read-only'}</Field>
          <Field label="Programme catalogue source">{`${data.catalogue_manifest.source_document}, as at ${data.catalogue_manifest.source_as_at}`}</Field>
          <Field label="Application intakes">{data.catalogue_manifest.intake_tokens.map(formatIntake).join(', ')}</Field>
          <Field label="SPM subjects recognised">{data.subject_catalogue.subjects}</Field>
        </dl>
        <TechnicalDetails className="mt-4">
          <p>{data.subject_catalogue.name}, version {data.subject_catalogue.version}</p>
          <p>Eligibility schema version {data.eligibility_schema.version}</p>
          <p>Shared policy {data.general_policy.id}, version {data.general_policy.version}</p>
          <p>{data.catalogue_manifest.name}, manifest version {data.catalogue_manifest.version}</p>
          <p>Intake identifiers: {data.catalogue_manifest.intake_tokens.join(', ')}</p>
        </TechnicalDetails>
      </Section>
      <Section id="system-features-title" title="Feature availability"
        description="Which parts of the system are switched on, and why some remain restricted.">
        <ul className="divide-y divide-slate-100">
          {info.features.map((feature) => (
            <li key={feature.name} className="flex flex-col gap-1 py-3 text-sm sm:flex-row sm:items-start sm:justify-between sm:gap-4">
              <div className="min-w-0"><p className="font-semibold text-slate-900">{feature.name}</p><p className="text-slate-600">{feature.note}</p></div>
              <span className="shrink-0"><Badge tone={featureState(feature.state).tone}>{featureState(feature.state).label}</Badge></span>
            </li>
          ))}
        </ul>
      </Section>
      <Section id="system-announcements-title" title="Announcements"
        description="Draft, publish and archive announcements. Published announcements are shown to signed-in students: the three latest on the student dashboard and all of them on the Announcements page. Drafts and archived announcements are never shown.">
        <Announcements />
      </Section>
    </div>
  );
};

export default AdminSystem;
