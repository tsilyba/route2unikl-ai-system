// frontend/src/components/student/SubjectPicker.jsx
//
// Searchable SPM subject picker (Student Batch 1). Options come from the backend's canonical subject catalogue
// (GET /api/me/academic-reference); a subject already chosen in another row is not offered again.
import { useId, useState } from 'react';
import { searchSubjects, subjectNameFor } from '../../utils/academicProfile';

const SubjectPicker = ({ subjects, value, excludeIds, onChange, disabled, label }) => {
  const listId = useId();
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const selectedName = subjectNameFor(subjects, value);
  const options = searchSubjects(subjects, query, excludeIds.filter((id) => id !== value));

  const choose = (id) => {
    onChange(id);
    setQuery('');
    setOpen(false);
  };

  return (
    <div className="relative min-w-0 flex-1">
      <input
        type="text"
        role="combobox"
        aria-label={label}
        aria-expanded={open}
        aria-controls={listId}
        aria-autocomplete="list"
        disabled={disabled}
        value={open ? query : selectedName}
        placeholder={selectedName || 'Search subject (name, BM/English or code)'}
        onFocus={() => { setQuery(''); setOpen(true); }}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onChange={(e) => { setQuery(e.target.value); setOpen(true); }}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && open && options[0]) { e.preventDefault(); choose(options[0].id); }
          if (e.key === 'Escape') setOpen(false);
        }}
        className="w-full p-2 border rounded-lg font-bold text-sm bg-white focus:ring-2 focus:ring-blue-400 disabled:bg-gray-100"
      />
      {open && (
        <ul id={listId} role="listbox" className="absolute z-20 mt-1 max-h-60 w-full overflow-y-auto rounded-lg border bg-white shadow-lg">
          {options.length === 0 && <li className="px-3 py-2 text-sm text-gray-500">No matching subject. Try another name or the SPM code.</li>}
          {options.map((s) => (
            <li key={s.id} role="option" aria-selected={s.id === value}>
              <button type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => choose(s.id)}
                className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm hover:bg-blue-50 cursor-pointer">
                <span className="font-semibold text-gray-800">{s.name}</span>
                <span className="shrink-0 text-xs text-gray-400">{s.codes.join(', ')}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

export default SubjectPicker;
