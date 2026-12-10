// frontend/src/utils/assessment.test.js — node --test src/utils/assessment.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  AssessmentRequestError, RESULT_CAVEAT, RESULT_USE, answersFromProgress, areaInsight, canStart, describeAssessmentError,
  isAnswered, performanceAreas, progressPayload, resumeIndex, sourceLabel, submissionPayload,
} from './assessment.js';

const QUESTIONS = Array.from({ length: 3 }, (_, index) => ({ index, question: `Q${index}`, options: ['a', 'b', 'c', 'd'] }));
const SESSION = { session_id: 'session-abcdefghijklmnop', questions: QUESTIONS };

test('the submission carries only the session ID and option indices', () => {
  const payload = submissionPayload(SESSION, { 0: 1, 1: 0, 2: 3 });
  assert.deepEqual(payload, { session_id: SESSION.session_id, answers: [1, 0, 3] });
  assert.deepEqual(Object.keys(payload).sort(), ['answers', 'session_id']);
  assert.deepEqual(submissionPayload(SESSION, { 0: 1, 1: 0, 2: 3 }, 4),
    { session_id: SESSION.session_id, answers: [1, 0, 3], revision: 4 }, 'the revision this tab last saw');
});

test('autosave sends the selections so far (null when unanswered) and the revision, nothing else', () => {
  const payload = progressPayload(SESSION, { 0: 2, 2: 9 }, 3);
  assert.deepEqual(payload, { session_id: SESSION.session_id, answers: [2, null, null], revision: 3 });
});

test('saved selections are restored and the student resumes at the first unanswered question', () => {
  const restored = answersFromProgress(QUESTIONS, { answers: [1, null, 3], revision: 2 });
  assert.deepEqual(restored, { 0: 1, 2: 3 });
  assert.equal(resumeIndex(QUESTIONS, restored), 1);
  assert.equal(resumeIndex(QUESTIONS, {}), 0);
  assert.equal(resumeIndex(QUESTIONS, { 0: 0, 1: 1, 2: 2 }), 2, 'all answered: the last question');
  assert.deepEqual(answersFromProgress(QUESTIONS, { answers: [7, '1', true, 0] }), {}, 'invalid or extra values ignored');
  assert.deepEqual(answersFromProgress(QUESTIONS, null), {});
});

test('every question must be answered with one of its options', () => {
  assert.equal(isAnswered(QUESTIONS, { 0: 1, 1: 0, 2: 3 }), true);
  for (const answers of [{ 0: 1, 1: 0 }, { 0: 1, 1: 0, 2: 4 }, { 0: 1, 1: 0, 2: '1' }, { 0: 1, 1: 0, 2: -1 }, null]) {
    assert.equal(isAnswered(QUESTIONS, answers), false, JSON.stringify(answers));
    assert.throws(() => submissionPayload(SESSION, answers));
  }
  assert.equal(isAnswered([], {}), false);
});

test('start is offered only when there is nothing in progress', () => {
  assert.equal(canStart({ state: 'not_started', session: null }), true);
  assert.equal(canStart({ state: 'expired', session: {} }), true);
  assert.equal(canStart({ state: 'submitted', session: {} }), true);
  assert.equal(canStart({ state: 'in_progress', session: {} }), false);
});

test('the result shows a percentage per area, never the overall score or raw marks', () => {
  const result = {
    overall: { correct: 6, total: 10, score: 60 },
    general: { correct: 3, total: 4, score: 75 },
    fields: { 'Computing & Digital Technology': { correct: 2, total: 3, score: 66.67 },
      'Engineering & Technology': { correct: 1, total: 3, score: 33.33 } },
  };
  const areas = performanceAreas(result);
  assert.deepEqual(areas.map((a) => [a.label, a.percent, a.kind]), [['Computing & Digital Technology', 67, 'field'],
    ['Engineering & Technology', 33, 'field'], ['General reasoning', 75, 'general']]);
  const shown = JSON.stringify(areas);
  for (const hidden of ['Overall', '60', '6/10', '3/4', '2/3', '1/3', 'correct":', 'total']) {
    assert.equal(shown.includes(hidden), false, hidden);
  }
  assert.deepEqual(performanceAreas(null), []);
});

test('learning notes avoid pass/fail, aptitude labels and strong conclusions', () => {
  const notes = [0, 33.33, 34, 66.67, 67, 100].map((score) => areaInsight('Computing', score));
  assert.equal(new Set(notes).size, 3);
  const text = [...notes, RESULT_CAVEAT, RESULT_USE].join(' ').toLowerCase();
  for (const word of ['pass', 'fail', 'aptitude', 'talent', 'gifted', 'excellent', 'weak', 'strong', 'suited', 'guarantee']) {
    assert.equal(text.includes(word), false, word);
  }
  assert.match(RESULT_CAVEAT, /early indications/);
  assert.match(RESULT_USE, /never decides eligibility or admission/);
  assert.equal(areaInsight('Computing', undefined), '');
});

test('provider failures are explained, never hidden behind fallback questions', () => {
  const error = new AssessmentRequestError(503, 'ASSESSMENT_PROVIDER_UNAVAILABLE', 'server text');
  assert.match(describeAssessmentError(error), /could not be prepared/);
  assert.match(describeAssessmentError(new AssessmentRequestError(409, 'ACADEMIC_PROFILE_NOT_READY')), /academic results/);
  assert.equal(describeAssessmentError(new AssessmentRequestError(500, 'OTHER', 'Server says no')), 'Server says no');
  assert.match(describeAssessmentError(new TypeError('fetch failed')), /could not be reached/);
});

test('the source label states the provider and model actually used', () => {
  assert.match(sourceLabel({ demonstration: true }), /Demonstration questions/);
  assert.equal(sourceLabel({ demonstration: false, provider_label: 'OpenAI API', model_used: 'model-x-2026' }),
    'Questions prepared by OpenAI API (model: model-x-2026)');
});
