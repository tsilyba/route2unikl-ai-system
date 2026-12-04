// frontend/src/utils/adminProgrammes.test.js
//
// Tests for the Manage Programmes helpers (Admin Batch 1). No browser, Firebase or network.
//   node --test src/utils/adminProgrammes.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import {
  AdminProgrammesRequestError,
  buildProgrammeListQuery,
  changedDetailFields,
  checkDetails,
  checkIntakes,
  checkReason,
  checkResources,
  describeProgrammeRequestError,
  describeWriteError,
  getOperationLabel,
  getRuleStateLabel,
  hasActiveProgrammeFilters,
  isIsoDate,
  isValidProgramId,
  orderIntakes,
  parseEligibilityJson,
  programmeDetailPath,
  readErrorBody,
  readProgrammeFilters,
  subjectName,
  trimResources,
} from './adminProgrammes.js';

const TOKENS = ['2027-JAN-FEB', '2027-JUL', '2027-OCT'];
const RESOURCE = { title: 'Algebra', platform: 'Khan Academy', subject: 'Mathematics', link: 'https://example.test/a' };

describe('filters', () => {
  test('reads only known values from the URL', () => {
    const filters = readProgrammeFilters(new URLSearchParams(
      'search=  Diploma   IT &level=Diploma&status=deleted&institute=MIIT&rule_state=RULES_INCOMPLETE'));
    assert.deepEqual(filters, { search: 'Diploma IT', level: 'Diploma', status: '', institute: 'MIIT',
      ruleState: 'RULES_INCOMPLETE' });
    assert.equal(readProgrammeFilters(new URLSearchParams('institute=miit;x')).institute, '');
  });

  test('builds the API query, omitting empty values', () => {
    assert.equal(buildProgrammeListQuery({ search: '', level: '', status: '', institute: '', ruleState: '' }), '');
    assert.equal(buildProgrammeListQuery({ search: 'a52', level: 'Foundation', status: 'archived', institute: '',
      ruleState: 'RULES_PROVISIONAL' }), '?search=a52&level=Foundation&status=archived&rule_state=RULES_PROVISIONAL');
    assert.equal(hasActiveProgrammeFilters({ search: '', level: '', status: '', institute: '', ruleState: '' }), false);
    assert.equal(hasActiveProgrammeFilters({ search: '', level: '', status: 'active', institute: '', ruleState: '' }), true);
  });

  test('programme IDs and detail paths', () => {
    assert.equal(isValidProgramId('unikl_miit_diploma_it'), true);
    for (const bad of ['', 'Bad', 'a__b', '_a', 'a-b', 'x'.repeat(101), null]) assert.equal(isValidProgramId(bad), false);
    assert.equal(programmeDetailPath('unikl_a'), '/admin/programmes/unikl_a');
  });

  test('change-history labels, including drafts', () => {
    assert.equal(getOperationLabel('create_draft'), 'Programme draft created');
    assert.equal(getOperationLabel('update_draft'), 'Programme draft edited');
    assert.equal(getOperationLabel('withdraw_draft'), 'Programme draft withdrawn');
    assert.equal(getOperationLabel('archive'), 'Programme archived');
    assert.equal(getOperationLabel('something_else'), 'Other change');
  });

  test('rule state labels', () => {
    assert.equal(getRuleStateLabel('RULES_PROVISIONAL'), 'Provisional');
    assert.equal(getRuleStateLabel('SOMETHING'), 'Unknown');
    assert.equal(getRuleStateLabel('RULES_UNVERIFIED'), 'Unverified');
    assert.equal(getRuleStateLabel('RULES_UNVERIFIED', true), 'No rules yet');
  });
});

describe('form checks', () => {
  test('reason', () => {
    assert.match(checkReason('short'), /at least 10/);
    assert.match(checkReason('          '), /at least 10/);
    assert.match(checkReason('x'.repeat(501)), /at most 500/);
    assert.equal(checkReason('  Corrected   from the official page '), null);
  });

  test('details and changed fields', () => {
    const program = { short_description: 'A', knowledge_context: 'B', campuses: 'C', link: 'https://x.test' };
    assert.deepEqual(checkDetails(program), []);
    assert.equal(checkDetails({ ...program, link: 'http://x.test' }).length, 1);
    assert.equal(checkDetails({ ...program, campuses: '  ' }).length, 1);
    assert.deepEqual(changedDetailFields(program, { ...program, campuses: ' C ' }), {});
    assert.deepEqual(changedDetailFields(program, { ...program, campuses: ' D ' }), { campuses: 'D' });
  });

  test('resources', () => {
    assert.deepEqual(checkResources([RESOURCE]), []);
    assert.equal(checkResources([RESOURCE, RESOURCE]).length, 1);
    assert.equal(checkResources([{ ...RESOURCE, link: 'ftp://x' }]).length, 1);
    assert.equal(checkResources([{ ...RESOURCE, title: '' }]).length, 1);
    assert.ok(checkResources(Array.from({ length: 31 }, (_, i) => ({ ...RESOURCE, link: `https://x.test/${i}` }))).length >= 1);
    assert.deepEqual(trimResources([{ title: ' a ', platform: ' b', subject: 'c ', link: ' https://x.test ' }]),
      [{ title: 'a', platform: 'b', subject: 'c', link: 'https://x.test' }]);
  });

  test('intakes', () => {
    const good = { intakes: ['2027-JUL'], sourceDocument: 'List', sourceAsAt: '2026-11-26', active: true };
    assert.deepEqual(checkIntakes(good, TOKENS), []);
    assert.equal(checkIntakes({ ...good, intakes: [] }, TOKENS).length, 1);
    assert.deepEqual(checkIntakes({ ...good, intakes: [], active: false }, TOKENS), []);
    assert.equal(checkIntakes({ ...good, intakes: ['2027-MAR'] }, TOKENS).length, 1);
    assert.equal(checkIntakes({ ...good, sourceAsAt: '2026-02-30' }, TOKENS).length, 1);
    assert.deepEqual(orderIntakes(['2027-OCT', '2027-JAN-FEB'], TOKENS), ['2027-JAN-FEB', '2027-OCT']);
    assert.equal(isIsoDate('2026-12-03'), true);
    assert.equal(isIsoDate('03/12/2026'), false);
  });

  test('eligibility JSON and subject names', () => {
    assert.deepEqual(parseEligibilityJson('{"schema_version": 1}'), { value: { schema_version: 1 }, error: null });
    assert.match(parseEligibilityJson('[1]').error, /JSON object/);
    assert.match(parseEligibilityJson('{').error, /not valid JSON/);
    const subjects = [{ id: 'BAHASA_MELAYU', name: 'Bahasa Melayu' }];
    assert.equal(subjectName(subjects, 'BAHASA_MELAYU'), 'Bahasa Melayu');
    assert.equal(subjectName(subjects, '*'), 'Any subject');
    assert.equal(subjectName(subjects, 'UNKNOWN_ID'), 'UNKNOWN_ID');
  });
});

describe('errors', () => {
  test('reads service and request-validation error bodies', () => {
    const service = readErrorBody(409, { detail: { code: 'OPERATION_BLOCKED', message: 'x', reasons: ['r1', 2] } });
    assert.deepEqual([service.status, service.code, service.reasons], [409, 'OPERATION_BLOCKED', ['r1']]);
    const pydantic = readErrorBody(422, { detail: [{ loc: ['body', 'reason'], msg: 'Field required' }] });
    assert.deepEqual([pydantic.code, pydantic.reasons], ['REQUEST_INVALID', ['reason: Field required']]);
    assert.equal(readErrorBody(500, null).code, null);
  });

  test('load errors keep the Manage Users sign-out behaviour', () => {
    const auth = (status, code) => Object.assign(new Error('x'), { name: 'ApiAuthError', status, code });
    assert.equal(describeProgrammeRequestError(auth(401)).autoSignOut, true);
    assert.equal(describeProgrammeRequestError(auth(403)).kind, 'forbidden');
    assert.equal(describeProgrammeRequestError(new TypeError('fetch')).kind, 'server-unreachable');
    assert.equal(describeProgrammeRequestError(new AdminProgrammesRequestError(404, 'PROGRAM_NOT_FOUND')).kind, 'not-found');
    assert.equal(describeProgrammeRequestError(new AdminProgrammesRequestError(409, 'PROGRAM_INVALID', ['status'])).kind, 'invalid');
    assert.equal(describeProgrammeRequestError(new AdminProgrammesRequestError(503)).retry, true);
  });

  test('write errors never claim success and offer a reload when the state is uncertain', () => {
    const changed = describeWriteError(new AdminProgrammesRequestError(409, 'PROGRAM_CHANGED'));
    assert.equal(changed.reload, true);
    assert.match(changed.message, /Nothing was saved/);
    const unknown = describeWriteError(new AdminProgrammesRequestError(503, 'WRITE_OUTCOME_UNKNOWN'));
    assert.equal(unknown.reload, true);
    assert.match(unknown.message, /may or may not/);
    const blocked = describeWriteError(new AdminProgrammesRequestError(409, 'OPERATION_BLOCKED', ['why']));
    assert.deepEqual([blocked.title, blocked.reasons], ['This change is not allowed', ['why']]);
    assert.match(describeWriteError(new AdminProgrammesRequestError(404)).message, /local Firebase emulators/);
    for (const error of [changed, unknown, blocked]) assert.notEqual(error.tone, 'success');
    const taken = describeWriteError(new AdminProgrammesRequestError(409, 'PROGRAMME_CODE_IN_USE'));
    assert.match(taken.message, /Nothing was saved/);
  });
});
