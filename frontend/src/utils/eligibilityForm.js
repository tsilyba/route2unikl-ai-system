// frontend/src/utils/eligibilityForm.js
//
// Pure helpers for the form-based structured-eligibility editor (Admin Batch 2). Plain JavaScript, testable with:
//   node --test src/utils/eligibilityForm.test.js
//
// Principle: the form edits a deep copy of the stored object and changes only the values the admin touches. Anything
// the form does not support (any-of alternatives, published references, scope, general policy, existing sources and
// owner interpretations) is never rewritten, so an untouched object is returned exactly as stored. The server
// validates every save again (schema v1, storage, provenance, verification and revision rules).

// Mirrors backend/services/eligibility_schema.py (the server is authoritative).
export const MIN_GRADES = Object.freeze(['A+', 'A', 'A-', 'B+', 'B', 'C+', 'C', 'D', 'E']);
export const EDITABLE_VERIFICATION = Object.freeze(['provisional', 'unverified', 'incomplete', 'source_conflict']);
export const SOURCE_KINDS = Object.freeze(['official', 'owner_supplied', 'secondary']);
export const CONDITION_KINDS = Object.freeze(['medical', 'colour_vision', 'interview', 'regulatory', 'other']);
export const UNRESOLVED_KINDS = Object.freeze(['missing_information', 'ambiguous_wording', 'source_conflict',
  'undefined_subject_group', 'unmapped_subject']);
export const OTHER_ROUTE_QUALIFICATIONS = Object.freeze(['SPMV', 'SVM', 'SKM', 'STPM', 'STAM', 'O_LEVEL', 'A_LEVEL',
  'MATRICULATION', 'CERTIFICATE', 'DIPLOMA', 'APEL', 'INTERNATIONAL', 'OTHER']);
export const LIMITS = Object.freeze({ pathways: 4, requirements: 12, conditions: 8, minAtGrade: 3, substitutions: 4,
  unresolved: 20, otherRoutes: 12, sources: 20, interpretations: 20 });
export const WILDCARD = '*';

export const clone = (value) => JSON.parse(JSON.stringify(value));

// Applies `mutate` to a deep copy and returns the copy (the input is never changed).
export const edit = (eligibility, mutate) => {
  const next = clone(eligibility);
  mutate(next);
  return next;
};

// Optional text: an empty value removes the key (the schema rejects empty strings).
export const setOptionalText = (object, key, value) => {
  if (value === '' || value === null || value === undefined) delete object[key];
  else object[key] = value;
};

// Optional positive integer: empty removes the key.
export const setOptionalCount = (object, key, value) => {
  if (value === '' || value === null || value === undefined) {
    delete object[key];
    return;
  }
  const number = Number(value);
  object[key] = Number.isInteger(number) ? number : value;
};

// Citation lists: an empty list removes the key.
export const setCitations = (object, { sourceIds, interpretationIds }) => {
  if (sourceIds !== undefined) {
    if (sourceIds.length) object.source_ids = sourceIds;
    else delete object.source_ids;
  }
  if (interpretationIds !== undefined) {
    if (interpretationIds.length) object.interpretation_ids = interpretationIds;
    else delete object.interpretation_ids;
  }
};

export const isAnyOf = (item) => Boolean(item && Array.isArray(item.any_of));

// Every identifier used in the object (pathways, items, conditions, routes, unresolved, sources, interpretations).
export const collectIds = (eligibility) => {
  const ids = new Set();
  const add = (value) => typeof value === 'string' && ids.add(value);
  for (const list of ['sources', 'interpretations', 'unresolved', 'other_routes']) {
    for (const entry of eligibility?.[list] ?? []) add(entry?.id);
  }
  for (const pathway of eligibility?.pathways ?? []) {
    add(pathway?.id);
    for (const item of pathway?.requirements ?? []) {
      add(item?.id);
      for (const alternative of item?.any_of ?? []) for (const group of alternative ?? []) add(group?.id);
    }
    for (const condition of pathway?.conditions ?? []) add(condition?.id);
  }
  return ids;
};

// A new upper-case identifier not used anywhere in the object, e.g. "NEW-GROUP-3".
export const nextId = (eligibility, prefix, taken = new Set()) => {
  const used = new Set([...collectIds(eligibility), ...taken]);
  for (let n = 1; ; n += 1) {
    const candidate = `${prefix}-${n}`;
    if (!used.has(candidate)) return candidate;
  }
};

const firstCitation = (eligibility) => {
  const source = eligibility?.sources?.[0]?.id;
  return source ? { source_ids: [source] } : {};
};

export const newGroup = (eligibility, taken) => ({
  id: nextId(eligibility, 'GROUP', taken), subjects: [], min_grade: 'C', count: 1, exclusive: false,
});

export const newPathway = (eligibility) => ({
  id: nextId(eligibility, 'PATHWAY'), label: 'New pathway', requirements: [], conditions: [], min_credits: 5,
  ...firstCitation(eligibility),
});

export const newCondition = (eligibility) => ({
  id: nextId(eligibility, 'CONDITION'), kind: 'other', text: 'Describe the condition', ...firstCitation(eligibility),
});

export const newUnresolved = (eligibility) => ({
  id: nextId(eligibility, 'UNRESOLVED'), kind: 'missing_information', text: 'Describe what is unresolved',
});

export const newOtherRoute = (eligibility) => ({
  id: nextId(eligibility, 'ROUTE'), qualification: 'OTHER', text: 'Describe the route',
  source_ids: eligibility?.sources?.[0]?.id ? [eligibility.sources[0].id] : [],
});

export const newSource = (eligibility) => ({ id: nextId(eligibility, 'SRC'), kind: 'official', title: '' });

export const newInterpretation = (eligibility, today) => ({
  id: nextId(eligibility, 'OWNER-INT'), text: '', approved_by: 'project_owner', approved_on: today,
});

// A copy of a pathway with fresh identifiers for it and everything it declares (used to express alternatives as
// separate pathways, the storable form of "one of these subject sets").
export const duplicatePathway = (eligibility, pathway) => {
  const copy = clone(pathway);
  const taken = new Set();
  const fresh = (prefix) => {
    const id = nextId(eligibility, prefix, taken);
    taken.add(id);
    return id;
  };
  copy.id = fresh('PATHWAY');
  copy.label = `${pathway.label} (copy)`;
  for (const item of copy.requirements ?? []) {
    item.id = fresh(isAnyOf(item) ? 'ANY' : 'GROUP');
    for (const alternative of item.any_of ?? []) for (const group of alternative) group.id = fresh('GROUP');
  }
  for (const condition of copy.conditions ?? []) condition.id = fresh('CONDITION');
  return copy;
};

// Group subjects: the wildcard is exclusive; substitutions must refer to listed subjects.
export const toggleSubject = (group, subjectId) => {
  if (subjectId === WILDCARD) {
    group.subjects = group.subjects.includes(WILDCARD) ? [] : [WILDCARD];
    delete group.substitutions;
    return;
  }
  const current = group.subjects.filter((id) => id !== WILDCARD);
  group.subjects = current.includes(subjectId) ? current.filter((id) => id !== subjectId) : [...current, subjectId];
  if (group.substitutions) {
    group.substitutions = group.substitutions.filter((s) => group.subjects.includes(s.subject_id)
      && group.subjects.includes(s.replaces));
    if (!group.substitutions.length) delete group.substitutions;
  }
};

// Parts shown read-only by the form (preserved unchanged), with a readable location.
export const unsupportedParts = (eligibility) => {
  const parts = [];
  (eligibility?.pathways ?? []).forEach((pathway, p) => {
    (pathway?.requirements ?? []).forEach((item) => {
      if (isAnyOf(item)) parts.push(`Pathway ${p + 1} (${pathway.id}), requirement ${item.id}: any-of alternatives`);
      else if (item?.published_references) {
        parts.push(`Pathway ${p + 1} (${pathway.id}), group ${item.id}: published references`);
      }
    });
  });
  return parts;
};

// Sources and interpretations that existed when editing started are locked (provenance).
export const lockedIds = (original) => new Set([
  ...(original?.sources ?? []).map((s) => s.id),
  ...(original?.interpretations ?? []).map((i) => i.id),
]);

// A starting object for a programme or draft without rules: provisional baseline structure, no pathways yet.
export const emptyEligibility = (today) => ({
  schema_version: 1,
  revision: 1,
  scope: { qualification: 'SPM', from_exam_year: 2021 },
  general_policy: { id: 'DIRECT_SPM_GENERAL', version: 1 },
  verification: { status: 'unverified' },
  applicability: { status: 'unconfirmed', intakes: [] },
  sources: [{ id: 'SRC-1', kind: 'official', title: 'Source title', accessed: today }],
  pathways: [],
});

// ------------------------------------------------------------------------------- editor state (form | advanced JSON)
const parseObject = (text) => {
  try {
    const value = JSON.parse(text);
    if (!value || typeof value !== 'object' || Array.isArray(value)) {
      return { value: null, error: 'The eligibility rules must be a JSON object.' };
    }
    return { value, error: null };
  } catch (error) {
    return { value: null, error: `This is not valid JSON: ${error.message}` };
  }
};

export const startRulesState = (eligibility) => ({
  mode: 'form', value: clone(eligibility), text: JSON.stringify(eligibility, null, 2), error: null,
});

// Switching to the advanced editor shows the current form value; switching back parses the JSON first.
export const switchRulesMode = (state, mode) => {
  if (mode === state.mode) return state;
  if (mode === 'json') return { ...state, mode, text: JSON.stringify(state.value, null, 2), error: null };
  const parsed = parseObject(state.text);
  if (parsed.error) return { ...state, error: parsed.error };
  return { ...state, mode: 'form', value: parsed.value, error: null };
};

export const currentRules = (state) => (state.mode === 'form' ? { value: state.value, error: null } : parseObject(state.text));
