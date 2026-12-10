// frontend/src/components/student/OcrConsentModal.jsx
//
// Privacy consent for reading a result slip (Student Batch 1B). The notice text comes from the server
// (GET /api/me/ocr/status), so the decision recorded is for exactly the version shown. The checkbox starts unchecked;
// "Agree and Continue" stays disabled until it is ticked. "Enter Manually" records a decline and returns to the form.
// Agreeing does not by itself enable uploading: the server also requires a provider permitted by policy.
import { useEffect, useId, useRef, useState } from 'react';

const OcrConsentModal = ({ notice, pending, error, onAgree, onDecline, onClose }) => {
  const [checked, setChecked] = useState(false);
  const titleId = useId();
  const dialogRef = useRef(null);

  useEffect(() => {
    dialogRef.current?.focus();
    const onKey = (event) => { if (event.key === 'Escape' && !pending) onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose, pending]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div ref={dialogRef} tabIndex={-1} role="dialog" aria-modal="true" aria-labelledby={titleId}
        className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-2xl bg-white shadow-xl outline-none">
        <div className="border-b p-5">
          <h2 id={titleId} className="text-xl font-bold text-gray-800">Before you upload your result slip</h2>
          <p className="mt-1 text-xs text-gray-500">Privacy notice {notice.version}</p>
        </div>
        <div className="space-y-4 overflow-y-auto p-5 text-sm text-gray-700">
          {notice.sections.map((section) => (
            <section key={section.heading}>
              <h3 className="font-bold text-gray-800">{section.heading}</h3>
              <p className="mt-1">{section.text}</p>
            </section>
          ))}
        </div>
        <div className="space-y-3 border-t p-5">
          <label className="flex items-start gap-3 text-sm text-gray-800">
            <input type="checkbox" className="mt-1 h-4 w-4" checked={checked} disabled={pending}
              onChange={(e) => setChecked(e.target.checked)} />
            <span>I have read this notice and agree that my result slip image is sent to {notice.provider_label} to read
              my subjects and grades.</span>
          </label>
          {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-2 text-sm text-red-800">{error}</p>}
          <div className="flex flex-col gap-3 sm:flex-row">
            <button type="button" disabled={!checked || pending} onClick={onAgree}
              className="flex-1 rounded-xl bg-blue-600 py-3 font-bold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-gray-300 disabled:text-gray-600 cursor-pointer">
              {pending ? 'Saving…' : 'Agree and Continue'}
            </button>
            <button type="button" disabled={pending} onClick={onDecline}
              className="flex-1 rounded-xl border border-gray-300 bg-white py-3 font-bold text-gray-800 hover:bg-gray-50 cursor-pointer">
              Enter Manually
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default OcrConsentModal;
