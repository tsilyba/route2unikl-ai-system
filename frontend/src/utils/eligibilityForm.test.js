// frontend/src/utils/eligibilityForm.test.js
//
// Tests for the form-based eligibility editor helpers (Admin Batch 2). No browser, Firebase or network; reads the
// committed reviewed 2027 artefact (read-only) to prove that untouched rules round-trip unchanged.
//   node --test src/utils/eligibilityForm.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  clone,
  collectIds,
  duplicatePathway,
  edit,
  emptyEligibility,
  lockedIds,
  newGroup,
  newPathway,
  nextId,
  setCitations,
  setOptionalCount,
  setOptionalText,
  toggleSubject,
  unsupportedParts,
} from './eligibilityForm.js';

const ARTEFACT = new URL(
  '../../../backend/data/catalogue/reviewed/unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json',
  import.meta.url,
);
const REVIEWED = JSON.parse(readFileSync(ARTEFACT, 'utf-8')).programmes.map((p) => p.eligibility);
const byCode = (code) => clone(JSON.parse(readFileSync(ARTEFACT, 'utf-8')).programmes
  .find((p) => p.programme_code === code).eligibility);

describe('round trip', () => {
  test('every reviewed object is unchanged by a no-op edit (same JSON, same key order)', () => {
    assert.equal(REVIEWED.length, 35);
    for (const eligibility of REVIEWED) {
      const same = edit(eligibility, (draft) => {
        setOptionalText(draft.verification, 'notes', draft.verification.notes);
        setOptionalCount(draft.pathways[0] ?? {}, 'min_credits', draft.pathways[0]?.min_credits);
      });
      assert.equal(JSON.stringify(same), JSON.stringify(eligibility));
    }
  });

  test('edit never changes its input', () => {
    const original = byCode('A52');
    const frozen = JSON.stringify(original);
    const next = edit(original, (draft) => { draft.notes = 'changed'; });
    assert.equal(JSON.stringify(original), frozen);
    assert.equal(next.notes, 'changed');
  });
});

describe('optional values', () => {
  test('empty text, counts and citations remove their keys', () => {
    const object = { notes: 'x', min_credits: 5, source_ids: ['A'], interpretation_ids: ['B'] };
    setOptionalText(object, 'notes', '');
    setOptionalCount(object, 'min_credits', '');
    setCitations(object, { sourceIds: [], interpretationIds: [] });
    assert.deepEqual(object, {});
    setOptionalCount(object, 'min_credits', '3');
    assert.equal(object.min_credits, 3);
  });
});

describe('identifiers and new elements', () => {
  test('new identifiers never collide', () => {
    const eligibility = byCode('A52');
    const ids = collectIds(eligibility);
    const group = newGroup(eligibility);
    assert.ok(!ids.has(group.id));
    assert.match(group.id, /^[A-Z0-9]+(?:[-_][A-Z0-9]+)*$/);
    assert.notEqual(nextId(eligibility, 'GROUP', new Set([group.id])), group.id);
    const pathway = newPathway(eligibility);
    assert.deepEqual(pathway.source_ids, [eligibility.sources[0].id]);
  });

  test('a duplicated pathway gets fresh identifiers everywhere and keeps its content', () => {
    const eligibility = byCode('T07');
    const original = eligibility.pathways[0];
    const copy = duplicatePathway(eligibility, original);
    const before = collectIds(eligibility);
    const copyIds = collectIds({ pathways: [copy] });
    for (const id of copyIds) assert.ok(!before.has(id), id);
    assert.equal(copy.requirements.length, original.requirements.length);
    assert.deepEqual(copy.requirements.map((r) => r.subjects), original.requirements.map((r) => r.subjects));
    assert.deepEqual(copy.source_ids, original.source_ids);
  });
});

describe('subjects', () => {
  test('the wildcard is exclusive and substitutions follow the subject list', () => {
    const group = { subjects: ['MATEMATIK', 'MATEMATIK_TAMBAHAN'], substitutions: [
      { subject_id: 'MATEMATIK_TAMBAHAN', replaces: 'MATEMATIK', source_ids: ['X'] }] };
    toggleSubject(group, 'FIZIK');
    assert.deepEqual(group.subjects, ['MATEMATIK', 'MATEMATIK_TAMBAHAN', 'FIZIK']);
    assert.equal(group.substitutions.length, 1);
    toggleSubject(group, 'MATEMATIK');
    assert.equal(group.substitutions, undefined);
    toggleSubject(group, '*');
    assert.deepEqual(group.subjects, ['*']);
    toggleSubject(group, 'KIMIA');
    assert.deepEqual(group.subjects, ['KIMIA']);
  });
});

describe('read-only parts and provenance', () => {
  test('any-of and published references are reported as read-only', () => {
    const eligibility = byCode('A52');
    eligibility.pathways[0].requirements.push({ id: 'ANY-1', any_of: [[], []] });
    assert.ok(unsupportedParts(eligibility).some((p) => p.includes('ANY-1')));
    const withReferences = REVIEWED.find((e) => JSON.stringify(e).includes('published_references'));
    if (withReferences) assert.ok(unsupportedParts(withReferences).some((p) => p.includes('published references')));
  });

  test('existing sources and interpretations are locked; an empty object starts unverified', () => {
    const eligibility = byCode('U50');
    const locked = lockedIds(eligibility);
    for (const source of eligibility.sources) assert.ok(locked.has(source.id));
    for (const entry of eligibility.interpretations) assert.ok(locked.has(entry.id));
    const empty = emptyEligibility('2026-12-03');
    assert.equal(empty.verification.status, 'unverified');
    assert.deepEqual(empty.pathways, []);
  });
});

describe('editor modes', () => {
  test('form and advanced JSON stay in sync, and invalid JSON keeps the advanced mode', async () => {
    const { startRulesState, switchRulesMode, currentRules } = await import('./eligibilityForm.js');
    const state = startRulesState(byCode('A52'));
    const json = switchRulesMode({ ...state, value: { ...state.value, notes: 'n' } }, 'json');
    assert.equal(JSON.parse(json.text).notes, 'n');
    assert.equal(switchRulesMode({ ...json, text: '{' }, 'form').mode, 'json');
    assert.match(switchRulesMode({ ...json, text: '{' }, 'form').error, /not valid JSON/);
    assert.equal(switchRulesMode(json, 'form').value.notes, 'n');
    assert.deepEqual(currentRules(json).value, JSON.parse(json.text));
    assert.match(currentRules({ mode: 'json', text: '[]' }).error, /JSON object/);
  });
});
