// frontend/src/utils/ocr.test.js
//   node --test src/utils/ocr.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { MANUAL_FALLBACK, OcrRequestError, checkImageFile, consentPayload, describeOcrError, readerState } from './ocr.js';

const LIMITS = { max_bytes: 5 * 1024 * 1024, types: ['image/jpeg', 'image/png', 'image/webp'] };
const NOTICE = { version: 'ocr-consent-2026-12-05-v1', purpose: 'spm_result_slip_reading', provider: 'gemini',
  provider_label: 'Google Gemini API (Google AI Studio)', sections: [] };

describe('consent', () => {
  test('the decision names exactly the notice that was shown, and only an explicit true is consent', () => {
    assert.deepEqual(consentPayload(NOTICE, true),
      { version: NOTICE.version, purpose: NOTICE.purpose, provider: 'gemini', accepted: true });
    assert.equal(consentPayload(NOTICE, 'yes').accepted, false);
    assert.equal(consentPayload(NOTICE, undefined).accepted, false);
  });

  test('consent alone never shows the upload: the server must also report reading as enabled', () => {
    assert.equal(readerState(null), 'loading');
    assert.equal(readerState({ enabled: true, consent: { valid: false } }), 'needs-consent');
    assert.equal(readerState({ enabled: true, consent: { valid: false, outdated: true } }), 'consent-outdated');
    assert.equal(readerState({ enabled: false, consent: { valid: true } }), 'consented-but-unavailable');
    assert.equal(readerState({ enabled: true, consent: { valid: true } }), 'ready-to-upload');
  });
});

describe('file checks and errors', () => {
  test('type and size are checked before sending', () => {
    assert.equal(checkImageFile({ type: 'image/png', size: 200_000 }, LIMITS), null);
    assert.match(checkImageFile({ type: 'application/pdf', size: 200_000 }, LIMITS), /JPEG, PNG or WebP/);
    assert.match(checkImageFile({ type: 'image/jpeg', size: 6 * 1024 * 1024 }, LIMITS), /too large \(maximum 5 MB\)/);
    assert.match(checkImageFile({ type: 'image/webp', size: 10 }, LIMITS), /too small/);
    assert.match(checkImageFile(null, LIMITS), /Choose/);
  });

  test('every failure offers manual entry', () => {
    assert.equal(describeOcrError(new OcrRequestError(503, 'OCR_UNAVAILABLE', `Not available. ${MANUAL_FALLBACK}`)),
      `Not available. ${MANUAL_FALLBACK}`);
    assert.match(describeOcrError(new TypeError('fetch')), /manually/);
    assert.match(describeOcrError(new OcrRequestError(500)), /manually/);
  });
});
