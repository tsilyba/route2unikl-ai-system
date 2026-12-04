// frontend/src/utils/adminLabels.test.js
//   node --test src/utils/adminLabels.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import {
  backendModeLabel,
  featureState,
  formatIntake,
  formatIntakes,
  gradeRequirement,
  humanise,
  linkLabel,
  suggestProgrammeId,
} from './adminLabels.js';

describe('display labels (stored values unchanged)', () => {
  test('intake tokens', () => {
    assert.equal(formatIntake('2027-JAN-FEB'), 'January/February 2027');
    assert.equal(formatIntake('2027-JUL'), 'July 2027');
    assert.equal(formatIntake('2027-OCT'), 'October 2027');
    assert.equal(formatIntake('intake_a'), 'intake_a');
    assert.equal(formatIntakes(['2027-JUL', '2027-OCT']), 'July 2027, October 2027');
    assert.equal(formatIntakes([]), 'None recorded');
  });

  test('statuses, grades, features and modes', () => {
    assert.equal(humanise('source_conflict'), 'Source conflict');
    assert.equal(humanise('PROVISIONAL'), 'Provisional');
    assert.equal(humanise(''), '—');
    assert.equal(gradeRequirement('C'), 'Credit (C or above)');
    assert.equal(gradeRequirement('E'), 'Pass (E or above)');
    assert.equal(gradeRequirement('B'), 'Grade B or above');
    assert.equal(gradeRequirement('NONE'), 'No minimum');
    assert.equal(featureState('restricted').label, 'Restricted');
    assert.equal(featureState('something_new').label, 'Something new');
    assert.match(backendModeLabel('emulator'), /Local development/);
  });

  test('links and programme-ID suggestions', () => {
    assert.equal(linkLabel('https://www.unikl.edu.my/programme/x'), 'unikl.edu.my');
    assert.equal(linkLabel('not a url'), 'link');
    assert.equal(suggestProgrammeId({ institute: 'MIIT', level: 'Diploma', title: 'Diploma in Data Science & AI' }),
      'unikl_miit_diploma_data_science_ai');
    assert.match(suggestProgrammeId({ institute: '', level: '', title: '' }), /^unikl$/);
  });
});
