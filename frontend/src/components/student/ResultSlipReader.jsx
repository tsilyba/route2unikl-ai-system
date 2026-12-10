// frontend/src/components/student/ResultSlipReader.jsx
//
// The "read my result slip" panel for SPM leavers (Student Batch 1B): server status, the consent modal, and the upload
// when — and only when — the server reports reading as enabled. Manual entry is always available and never depends on
// consent. A successful reading becomes an unconfirmed draft that the page shows for review; the saved results are
// not changed until the student confirms.
//
// Developer demonstration (AR.3): when the SERVER reports mode 'developer_demo' (local emulators, a listed developer
// account, fictional slips only), a notice says so. The browser cannot switch this mode on.
import { useCallback, useEffect, useMemo, useState } from 'react';
import OcrConsentModal from './OcrConsentModal';
import { MANUAL_FALLBACK, checkImageFile, consentPayload, describeOcrError, readerState } from '../../utils/ocr';
import { fetchOcrStatus, recordOcrConsent, uploadResultSlip } from '../../utils/ocrApi';

const focusManualEntry = () => {
  const form = document.getElementById('academic-profile-form');
  form?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  form?.querySelector('select, input')?.focus();
};

const ResultSlipReader = ({ disabled, onReading }) => {
  const [status, setStatus] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [modal, setModal] = useState({ open: false, pending: false, error: null });
  const [file, setFile] = useState(null);
  const [upload, setUpload] = useState({ pending: false, error: null });
  // A local preview of the chosen image (never uploaded until "Read the slip"); released when it changes.
  const preview = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const load = useCallback(async () => {
    try {
      setStatus(await fetchOcrStatus());
      setLoadError(null);
    } catch (error) {
      setLoadError(describeOcrError(error));
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchOcrStatus()
      .then((value) => { if (active) setStatus(value); })
      .catch((error) => { if (active) setLoadError(describeOcrError(error)); });
    return () => { active = false; };
  }, []);

  const decide = async (accepted) => {
    setModal((m) => ({ ...m, pending: true, error: null }));
    try {
      setStatus(await recordOcrConsent(consentPayload(status.notice, accepted)));
      setModal({ open: false, pending: false, error: null });
      if (!accepted) focusManualEntry();
    } catch (error) {
      if (!accepted) {               // declining must never block manual entry
        setModal({ open: false, pending: false, error: null });
        focusManualEntry();
        return;
      }
      setModal({ open: true, pending: false, error: describeOcrError(error) });
    }
  };

  const send = async () => {
    const problem = checkImageFile(file, status?.limits);
    if (problem) {
      setUpload({ pending: false, error: problem });
      return;
    }
    setUpload({ pending: true, error: null });
    try {
      const updated = await uploadResultSlip(file);
      setUpload({ pending: false, error: null });
      setFile(null);
      onReading(updated);
    } catch (error) {
      setUpload({ pending: false, error: describeOcrError(error) });
      load();
    }
  };

  if (loadError) {
    return <p className="mt-1 text-gray-600">Reading a result slip is unavailable right now. {MANUAL_FALLBACK}</p>;
  }
  const state = readerState(status);
  if (state === 'loading') return <p className="mt-1 text-gray-500">Checking whether result-slip reading is available…</p>;

  return (
    <div className="mt-2 space-y-3">
      {status?.mode === 'developer_demo' && (
        <p className="rounded-lg border border-purple-300 bg-purple-50 p-2 text-xs font-semibold text-purple-900">
          Developer demonstration (local emulators): only the approved fictional result slips can be read, and they are
          sent to Google Gemini. Not available to students.
        </p>
      )}
      {(state === 'needs-consent' || state === 'consent-outdated') && (
        <>
          <p className="text-gray-600">
            {state === 'consent-outdated' ? 'The privacy notice has changed since you last agreed. ' : ''}
            You can upload a photo of your result slip instead of typing your results. You will see a privacy notice first.
          </p>
          <button type="button" disabled={disabled} onClick={() => setModal({ open: true, pending: false, error: null })}
            className="rounded-lg bg-blue-600 px-3 py-2 font-bold text-white hover:bg-blue-700 disabled:opacity-60 cursor-pointer">
            Read my result slip
          </button>
        </>
      )}

      {state === 'consented-but-unavailable' && (
        <div className="space-y-2">
          <p className="text-gray-700">Your consent is recorded, but reading result slips is not available yet. {status.reason}</p>
          <p className="text-gray-700">{MANUAL_FALLBACK}</p>
          <button type="button" onClick={() => decide(false)}
            className="text-xs font-bold text-blue-600 underline cursor-pointer">Withdraw my consent</button>
        </div>
      )}

      {state === 'ready-to-upload' && (
        <div className="space-y-2">
          <p className="text-gray-700">Crop or cover your name, identity card number, index number and school before uploading.</p>
          <input type="file" accept={(status.limits?.types ?? []).join(',')} disabled={disabled || upload.pending}
            aria-label="Result slip image" className="block w-full text-sm"
            onChange={(e) => { setFile(e.target.files?.[0] ?? null); setUpload({ pending: false, error: null }); }} />
          {preview && (
            <figure className="rounded-lg border bg-white p-2">
              <img src={preview} alt="Preview of the selected result slip" className="max-h-64 w-full object-contain" />
              <figcaption className="mt-1 text-xs text-gray-500">{file.name}: check that this is the right image before reading it.</figcaption>
            </figure>
          )}
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={!file || disabled || upload.pending} onClick={send}
              className="rounded-lg bg-blue-600 px-3 py-2 font-bold text-white hover:bg-blue-700 disabled:opacity-60 cursor-pointer">
              {upload.pending ? 'Reading…' : 'Read the slip'}
            </button>
            <button type="button" disabled={upload.pending} onClick={() => decide(false)}
              className="text-xs font-bold text-blue-600 underline cursor-pointer">Withdraw my consent</button>
          </div>
          {upload.pending && (
            <p role="status" aria-live="polite" className="flex items-center gap-2 text-sm font-semibold text-blue-800">
              <span aria-hidden="true" className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-blue-600 border-t-transparent" />
              Reading your result slip… this usually takes a few seconds.
            </p>
          )}
          <p className="text-xs text-gray-500">Your saved results stay unchanged until you check and confirm the reading.</p>
        </div>
      )}

      {upload.error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-2 text-sm text-red-800">{upload.error}</p>}

      {modal.open && (
        <OcrConsentModal notice={status.notice} pending={modal.pending} error={modal.error}
          onAgree={() => decide(true)} onDecline={() => decide(false)}
          onClose={() => setModal({ open: false, pending: false, error: null })} />
      )}
    </div>
  );
};

export default ResultSlipReader;
