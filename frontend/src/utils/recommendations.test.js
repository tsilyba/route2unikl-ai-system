// frontend/src/utils/recommendations.test.js — node --test src/utils/recommendations.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  StudentApiError, assessmentLabel, breakdownRows, cardExplanations, claimLabel, commonUnmet, describeStudentApiError,
  evidenceMessage, groupedSections, guidanceGroups, hasPositiveOutcome, intakeLabel, intakeName, interestLabel,
  maximumNote, planActionLabel, planLink, provisionalCount, rankLabel, rankingMessage, scoreText, splitUnranked,
  tiedMessage, unmetText,
} from './recommendations.js';

const SCORE_70 = {
  value: 60.67, maximum: 70, used_for_ranking: ['academic', 'interest'],
  breakdown: [
    { component: 'academic', weight: 0.35, value: 73.33, used: true, points: 25.67 },
    { component: 'interest', weight: 0.35, value: 100, used: true, points: 35 },
    { component: 'assessment', weight: 0.3, value: null, used: false, points: null },
  ],
};

test('a score keeps its own maximum and is never rescaled to a percentage', () => {
  assert.equal(scoreText(SCORE_70), '60.67 / 70');
  assert.equal(scoreText({ value: 86, maximum: 100 }), '86 / 100');
  assert.equal(scoreText(null), '—');
  assert.match(maximumNote(SCORE_70), /Out of 70, not 100: assessment \(this field\) could not be compared/);
  assert.match(maximumNote(SCORE_70), /nothing is redistributed/);
  assert.doesNotMatch(JSON.stringify(breakdownRows(SCORE_70)), /86/);
  assert.deepEqual(breakdownRows(SCORE_70).map((r) => [r.label, r.weight, r.points]), [
    ['Academic results', '35%', '25.67'], ['Interest match', '35%', '35'], ['Assessment (this field)', '30%', 'Not counted']]);
});

test('ranks and ties are stated honestly', () => {
  assert.equal(rankLabel({ rank: 1, tied: false }), '#1');
  assert.equal(rankLabel({ rank: 2, tied: true }), 'Joint #2');
  assert.equal(rankLabel({ rank: null }), 'Not ranked');
  assert.match(rankingMessage({ status: 'tied_at_top' }), /than fit in a top three/);
  assert.equal(rankLabel({ rank: null, tied_at_cutoff: true }), 'Tied (not ranked)');
  assert.match(rankingMessage({ status: 'all_tied' }), /recommended equally/);
  assert.match(rankingMessage({ status: 'unranked' }), /without a ranking/);
  for (const status of ['ranked', 'all_tied', 'single_candidate', 'tied_at_top', 'unranked', 'no_candidates']) {
    assert.doesNotMatch(rankingMessage({ status }), /chance|probability|guarantee/i);
  }
});

test('interest and assessment evidence labels', () => {
  assert.match(interestLabel({ components: { interest: 100 }, interest_category: 'Business' }), /In your selected interests/);
  assert.match(interestLabel({ components: { interest: 0 }, interest_category: 'Marine' }), /Outside/);
  assert.match(interestLabel({ components: { interest: null } }), /No interest comparison/);
  const item = { components: { assessment: 66.67 }, interest_category: 'Computing', score: { used_for_ranking: ['academic', 'interest', 'assessment'], assessment_demonstration: true } };
  assert.equal(assessmentLabel(item, { status: 'server_validated' }), '66.67% in Computing (demonstration score)');
  assert.match(assessmentLabel(item, { status: 'stale' }), /different interests/);
  assert.match(assessmentLabel(item, { status: 'demonstration_excluded' }), /not used outside/);
  assert.equal(assessmentLabel({ components: { assessment: null } }, { status: 'not_attempted' }), 'No assessment result for this field');
});

test('Sejarah TH and zero eligible programmes are explained, not left empty', () => {
  const sejarah = { kind: 'general_policy', id: 'GP-SEJARAH-PASS', label: 'Pass in Sejarah' };
  const excluded = Array.from({ length: 31 }, (_, i) => ({ program_id: `p${i}`, evaluation: { unmet_requirements: [sejarah] } }));
  const response = { recommendations: [], unranked_eligible: [], explore_other_programmes: [], conditional_alternatives: [],
    excluded, requirements_not_established: [{ program_id: 'u50' }, { program_id: 'c50' }, { program_id: 'h50' }] };
  assert.equal(hasPositiveOutcome(response), false);
  assert.deepEqual(commonUnmet(response.excluded), [{ text: 'Pass in Sejarah', count: 31 }]);
  const groups = groupedSections(response);
  assert.deepEqual(groups.map((g) => g.id), ['unavailable', 'unmet']);
  assert.equal(groups[0].sections[0].name, 'requirements_not_established', 'incomplete rules are a separate group');
  assert.equal(unmetText({ kind: 'min_credits', required: 5, achieved: 3 }), 'At least 5 SPM credits (you have 3)');
});

test('sections are grouped and empty sections are hidden', () => {
  const response = { explore_other_programmes: [{ program_id: 'r05' }], conditional_alternatives: [{ program_id: 't07' }],
    admissions_review: [{ program_id: 'r03' }], unranked_eligible: [] };
  const groups = groupedSections(response);
  assert.deepEqual(groups.map((g) => [g.id, g.sections.map((s) => s.name)]),
    [['also', ['explore_other_programmes', 'conditional_alternatives']], ['check', ['admissions_review']]]);
  assert.equal(hasPositiveOutcome(response), true);
});

test('Form 4/5 guidance is grouped by status with interest matches first', () => {
  const groups = guidanceGroups([
    { program_id: 'a', guidance_status: 'below_published_minimum' },
    { program_id: 'b', guidance_status: 'on_track', interest_match: false },
    { program_id: 'c', guidance_status: 'on_track', interest_match: true },
  ]);
  assert.deepEqual(groups.map((g) => g.status), ['on_track', 'below_published_minimum']);
  assert.deepEqual(groups[0].items.map((i) => i.program_id), ['c', 'b']);
});

test('errors are explicit and never fall back', () => {
  assert.match(describeStudentApiError(new StudentApiError(404, 'STRUCTURED_RECOMMENDATIONS_DISABLED')), /not available/);
  assert.match(describeStudentApiError(new StudentApiError(409, 'ACADEMIC_PROFILE_NOT_READY')), /not an eligibility decision/);
  assert.match(describeStudentApiError(new StudentApiError(404, 'PROGRAMME_NOT_AVAILABLE')), /Choose a programme/);
  assert.match(describeStudentApiError(new TypeError('fetch failed')), /could not be reached/);
  assert.equal(planLink('unikl_miit_diploma_it'), '/preparation-plan?programId=unikl_miit_diploma_it');
  assert.equal(planLink('a&b'), '/preparation-plan?programId=a%26b');
});

test('the pages use only the authenticated API: no bundled JSON, legacy endpoint or client scoring', () => {
  for (const page of ['Recommendation.jsx', 'PreparationPlan.jsx']) {
    const source = readFileSync(new URL(`../pages/user/${page}`, import.meta.url), 'utf8');
    for (const forbidden of ['unikl_foundation_testplan', '/api/assessment/recommend', 'assessmentScore', '85', 'match_percentage',
      'ai_assessments', 'calculateClientSide']) {
      assert.equal(source.includes(forbidden), false, `${page} contains ${forbidden}`);
    }
  }
  const api = readFileSync(new URL('./recommendationApi.js', import.meta.url), 'utf8');
  assert.match(api, /\/api\/me\/recommendations/);
  assert.match(api, /\/api\/me\/preparation-plan/);
});

test('the pages are laid out mobile first (single column, wider breakpoints, scrollable tables)', () => {
  const recommendation = readFileSync(new URL('../pages/user/Recommendation.jsx', import.meta.url), 'utf8');
  const plan = readFileSync(new URL('../pages/user/PreparationPlan.jsx', import.meta.url), 'utf8');
  assert.match(recommendation, /grid-cols-1 lg:grid-cols-2/);
  assert.match(recommendation, /aria-label="Score breakdown"/, 'a stacked breakdown that fits narrow screens');
  assert.match(recommendation, /flex-col sm:flex-row/);
  assert.match(plan, /grid-cols-1 md:grid-cols-2/);
  assert.match(plan, /flex-col sm:flex-row/);
  for (const source of [recommendation, plan]) assert.doesNotMatch(source, /\bw-\[\d{4,}px\]|min-w-\[\d{3,}px\]/);
});

test('the ranking introduction names only the evidence actually used', () => {
  const twoParts = { status: 'ranked', components_used: ['academic', 'interest'] };
  for (const status of ['stale', 'demonstration_excluded', 'not_attempted', 'server_validated', 'invalid']) {
    const text = rankingMessage(twoParts, { status });
    assert.match(text, /uses your academic results and your interest match\./);
    assert.match(text, /not included/i, status);
    assert.doesNotMatch(text, /uses [^.]*assessment/, `${status}: never claims the assessment contributed`);
  }
  assert.match(rankingMessage(twoParts, { status: 'stale' }), /taken for different interests/);
  assert.match(rankingMessage(twoParts, { status: 'demonstration_excluded' }), /demonstration questions are not used/);
  const three = { status: 'ranked', components_used: ['academic', 'interest', 'assessment'], assessment_demonstration: true };
  assert.match(evidenceMessage(three, { status: 'server_validated' }),
    /uses your academic results, your interest match and your assessment result\. The assessment part is a demonstration score/);
  assert.equal(rankingMessage({ status: 'no_candidates', components_used: [] }, { status: 'stale' }),
    'No programme in your selected interests meets the published requirements with your recorded results.');
});

const scored = (id, value, extra = {}) => ({ program_id: id, title: id, score: { value, maximum: 70 }, ...extra });

test('a top-score tie the backend did not split is shown separately from lower unranked programmes', () => {
  const tied = ['a', 'b', 'c', 'd'].map((id) => scored(id, 70, { tied: true, tied_at_cutoff: true }));
  const lower = [scored('e', 61.25, { tied: false }), scored('f', 55, { tied: false })];
  const response = { ranking: { status: 'tied_at_top' }, recommendations: [], unranked_eligible: [...tied, ...lower] };
  const split = splitUnranked(response);
  assert.deepEqual(split.tied.map((i) => i.program_id), ['a', 'b', 'c', 'd']);
  assert.deepEqual(split.rest.map((i) => i.program_id), ['e', 'f']);
  assert.equal(split.position, 'top');
  const text = tiedMessage(split, { assessmentUsed: false });
  assert.match(text, /These 4 programmes in your selected interests share the highest matching score \(70 \/ 70\)/);
  assert.match(text, /cannot tell them apart/);
  assert.match(text, /Completing the assessment/);
  assert.doesNotMatch(tiedMessage(split, { assessmentUsed: true }), /Completing the assessment/);
  const groups = groupedSections(response);
  assert.deepEqual(groups[0].sections[0].items.map((i) => i.program_id), ['e', 'f'], 'only the lower programmes');
  assert.match(groups[0].sections[0].note, /lower matching scores/);
  assert.doesNotMatch(groups[0].sections[0].note, /equal|same score/, 'lower programmes are never called equal');
});

test('an unranked group is called tied only when every score is equal; a cut-off tie is the next place', () => {
  const equal = { ranking: { status: 'unranked' }, unranked_eligible: [scored('a', 50), scored('b', 50)] };
  assert.deepEqual(splitUnranked(equal).tied.map((i) => i.program_id), ['a', 'b']);
  const unequal = { ranking: { status: 'unranked' }, unranked_eligible: [scored('a', 50), scored('b', 40)] };
  assert.deepEqual(splitUnranked(unequal), { tied: [], position: 'top', rest: unequal.unranked_eligible });
  const cutoff = { ranking: { status: 'ranked' }, recommendations: [scored('r1', 70), scored('r2', 66)],
    unranked_eligible: [scored('x', 60, { tied_at_cutoff: true }), scored('y', 60, { tied_at_cutoff: true }), scored('z', 50)] };
  const split = splitUnranked(cutoff);
  assert.equal(split.position, 'next');
  assert.match(tiedMessage(split), /share the next matching score \(60 \/ 70\), more than the places left/);
  assert.deepEqual(split.rest.map((i) => i.program_id), ['z']);
});

test('intakes have student-friendly names and the identifier is kept', () => {
  assert.equal(intakeName('2027-JUL'), 'July 2027');
  assert.equal(intakeName('2026-SEP'), 'September 2026');
  assert.equal(intakeName('NOT_YET_LISTED'), 'Not listed yet');
  assert.equal(intakeName(null), 'Not selected');
  assert.equal(intakeName('2027-XYZ'), '2027-XYZ', 'an unknown token is shown unchanged');
  assert.equal(intakeLabel({ intended: '2027-JUL', availability: 'offered' }), 'July 2027 intake: offered');
});

test('provisional and confirmed are distinct, and the provisional explanation is stated once, not per card', () => {
  assert.match(claimLabel({ claim: 'provisional' }), /^Provisional: .*not yet confirmed for your intake/);
  assert.match(claimLabel({ claim: 'verified' }), /^Confirmed: /);
  const item = { claim: 'provisional', explanations: [
    { code: 'RULES_PROVISIONAL' }, { code: 'INTAKE_PROVISIONAL_BASELINE' }, { code: 'TIED' }, { code: 'ACADEMIC_COMPONENT' }] };
  assert.deepEqual(cardExplanations(item).map((r) => r.code), ['ACADEMIC_COMPONENT']);
  assert.equal(provisionalCount({ recommendations: [item, { claim: 'verified' }], explore_other_programmes: [item],
    excluded: [{ claim: undefined }] }), 2);
});

test('preparation buttons: a plan where requirements are met, guidance where unmet or uncertain', () => {
  for (const name of ['recommendations', 'unranked_eligible', 'explore_other_programmes', 'conditional_alternatives']) {
    assert.equal(planActionLabel(name), 'View preparation plan');
  }
  for (const name of ['excluded', 'admissions_review', 'requirements_not_established', 'other_routes',
    'more_information_needed', 'availability_unconfirmed', 'applicability_review', 'predictive_guidance']) {
    assert.equal(planActionLabel(name), 'View preparation guidance');
  }
});

test('student-facing pages carry no internal revision numbers or technical score names', () => {
  for (const page of ['Recommendation.jsx', 'PreparationPlan.jsx']) {
    const source = readFileSync(new URL(`../pages/user/${page}`, import.meta.url), 'utf8');
    for (const forbidden of ['revision', 'suitability index', 'Every programme requires', 'assessment_context',
      'underline">Preparation guidance']) {
      assert.equal(source.includes(forbidden), false, `${page} contains ${forbidden}`);
    }
  }
  const plan = readFileSync(new URL('../pages/user/PreparationPlan.jsx', import.meta.url), 'utf8');
  assert.match(plan, /assessment\.insight/, 'one assessment insight above the resources');
  assert.match(plan, /requirements\.message/, 'the provisional / confirmed status is shown');
  assert.match(plan, /assessment\.used \?/, 'the assessment is mentioned as evidence only when used');
});

test('shared navigation and progress have compact, accessible mobile forms', () => {
  const header = readFileSync(new URL('../components/Header.jsx', import.meta.url), 'utf8');
  assert.match(header, /aria-expanded=\{menuOpen\}/);
  assert.match(header, /aria-controls="mobile-menu"/);
  assert.match(header, /hidden sm:flex/);
  assert.match(header, /Escape/);
  const stepper = readFileSync(new URL('../components/Stepper.jsx', import.meta.url), 'utf8');
  assert.match(stepper, /md:hidden/);
  assert.match(stepper, /hidden md:flex/, 'the desktop stepper is kept');
  assert.match(stepper, /role="progressbar"/);
  assert.match(stepper, /Step \{current\} of \{total\}/);
  const css = readFileSync(new URL('../index.css', import.meta.url), 'utf8');
  assert.match(css, /\.firebase-emulator-warning/);
  assert.doesNotMatch(css, /firebase-emulator-warning[^}]*display:\s*none/, 'the emulator warning stays visible');
});
