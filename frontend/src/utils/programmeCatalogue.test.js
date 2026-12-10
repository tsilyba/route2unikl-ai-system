// frontend/src/utils/programmeCatalogue.test.js — node --test src/utils/programmeCatalogue.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { activeProgrammes, isActiveProgramme } from './programmeCatalogue.js';

const snapshotDoc = (id, data) => ({ id, data: () => data });

test('archived and malformed programme documents are not shown to students', () => {
  const docs = [
    snapshotDoc('unikl_a', { title: 'A', status: 'active' }),
    snapshotDoc('unikl_b', { title: 'B', status: 'archived' }),
    snapshotDoc('unikl_c', { title: 'C' }),
    snapshotDoc('unikl_d', { title: 'D', status: 'ACTIVE' }),
  ];
  assert.deepEqual(activeProgrammes(docs).map((p) => p.id), ['unikl_a']);
  assert.equal(activeProgrammes(docs)[0].title, 'A');
  assert.deepEqual(activeProgrammes(undefined), []);
  assert.equal(isActiveProgramme(null), false);
});

test('All Programmes and the Dashboard list programmes only through the active filter', () => {
  for (const page of ['AllPrograms.jsx', 'Dashboard.jsx']) {
    const source = readFileSync(new URL(`../pages/user/${page}`, import.meta.url), 'utf8');
    assert.match(source, /activeProgrammes\(querySnapshot\.docs\)/, page);
    assert.doesNotMatch(source, /querySnapshot\.docs\.map/, `${page} must not list every document`);
  }
});
