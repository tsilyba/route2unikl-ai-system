import { useState, useEffect, useMemo } from 'react';
import { db } from '../../firebase';
import { collection, getDocs } from 'firebase/firestore';
import { activeProgrammes } from '../../utils/programmeCatalogue';

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2';

const normalizeCampusList = (campuses) => {
  if (Array.isArray(campuses)) {
    return campuses.map((c) => String(c).trim()).filter(Boolean);
  }
  if (typeof campuses === 'string' && campuses.trim()) {
    return campuses.split(',').map((c) => c.trim()).filter(Boolean);
  }
  return [];
};

const AllPrograms = () => {
  const [programs, setPrograms] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedLevel, setSelectedLevel] = useState('');
  const [selectedSpecialisation, setSelectedSpecialisation] = useState('');
  const [selectedCampus, setSelectedCampus] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchPrograms = async () => {
      try {
        const querySnapshot = await getDocs(collection(db, 'programs'));
        const list = activeProgrammes(querySnapshot.docs); // archived programmes are not shown (M5-1)
        setPrograms(list);
        setLoading(false);
      } catch (err) {
        console.error('Error fetching programs:', err);
        setLoading(false);
      }
    };
    fetchPrograms();
  }, []);

  const specialisations = useMemo(() => {
    const set = new Set();
    programs.forEach((program) => {
      if (program.specialisation && String(program.specialisation).trim()) {
        set.add(String(program.specialisation).trim());
      }
    });
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [programs]);

  const campuses = useMemo(() => {
    const set = new Set();
    programs.forEach((program) => {
      normalizeCampusList(program.campuses).forEach((campus) => set.add(campus));
    });
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [programs]);

  const levels = useMemo(() => {
    const set = new Set();
    programs.forEach((program) => {
      if (program.level && String(program.level).trim()) {
        set.add(String(program.level).trim());
      }
    });
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [programs]);

  const filteredPrograms = useMemo(() => {
    const query = searchTerm.trim().toLowerCase();
    return programs.filter((program) => {
      const title = String(program.title || '').toLowerCase();
      const specialisation = String(program.specialisation || '').toLowerCase();
      const description = String(program.short_description || '').toLowerCase();
      const programCampuses = normalizeCampusList(program.campuses);
      const campusesText = programCampuses.join(' ').toLowerCase();

      const matchesSearch =
        !query ||
        title.includes(query) ||
        specialisation.includes(query) ||
        campusesText.includes(query) ||
        description.includes(query);

      const matchesLevel = !selectedLevel || program.level === selectedLevel;
      const matchesSpecialisation =
        !selectedSpecialisation ||
        String(program.specialisation || '').trim() === selectedSpecialisation;
      const matchesCampus =
        !selectedCampus || programCampuses.includes(selectedCampus);

      return matchesSearch && matchesLevel && matchesSpecialisation && matchesCampus;
    });
  }, [programs, searchTerm, selectedLevel, selectedSpecialisation, selectedCampus]);

  const hasActiveFilters = Boolean(
    searchTerm.trim() || selectedLevel || selectedSpecialisation || selectedCampus
  );

  const clearFilters = () => {
    setSearchTerm('');
    setSelectedLevel('');
    setSelectedSpecialisation('');
    setSelectedCampus('');
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-[#fcfaf5] py-12 px-4">
        <div className="max-w-6xl mx-auto bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-12 text-center">
          <div className="mx-auto mb-4 h-9 w-9 rounded-full border-4 border-slate-200 border-t-blue-700 animate-spin" aria-hidden="true" />
          <p className="text-sm font-bold text-slate-700" role="status">Loading...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#fcfaf5] py-6 sm:py-8 px-4 sm:px-6 pb-20 text-slate-900">
      <div className="max-w-6xl mx-auto space-y-6">
        {/* Hero Header Card */}
        <section className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-6 sm:p-8">
          <div className="flex flex-wrap items-center gap-2 mb-3">
            <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-blue-50 border border-slate-900 text-blue-800 text-[11px] font-bold uppercase tracking-wide">
              MQA Accredited
            </span>
            <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-[#fef3c7] border border-slate-900 text-slate-900 text-[11px] font-bold uppercase tracking-wide">
              {programs.length} Programmes
              {campuses.length > 0 ? ` · ${campuses.length} Campuses` : ''}
            </span>
          </div>

          <h1 className="text-2xl sm:text-4xl font-black tracking-tight text-slate-950">
            Explore UniKL Programmes
          </h1>
          <p className="mt-2 text-sm sm:text-base text-slate-600 max-w-2xl">
            Browse MQA-accredited Foundation and Diploma pathways across UniKL campuses.
          </p>
        </section>

        {/* Search & Filter Panel */}
        <section className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-5 sm:p-6 space-y-4">
          {/* Row 1: Search + Level Switcher */}
          <div className="flex flex-col lg:flex-row gap-3">
            <div className="flex-1">
              <label htmlFor="programme-search" className="sr-only">
                Search programmes
              </label>
              <input
                id="programme-search"
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search programme, campus (e.g. MIIT, BMI), or specialisation..."
                className="w-full px-4 py-2.5 bg-[#fcfaf5] border-2 border-slate-900 text-sm sm:text-base text-slate-900 placeholder:text-slate-500 focus:bg-white focus:border-blue-700 focus:ring-2 focus:ring-blue-600/20 outline-none transition"
              />
            </div>

            {levels.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 shrink-0" role="group" aria-label="Filter by level">
                <button
                  type="button"
                  aria-pressed={selectedLevel === ''}
                  onClick={() => setSelectedLevel('')}
                  className={`px-3.5 py-2.5 border-2 border-slate-900 text-xs font-extrabold uppercase tracking-wider transition cursor-pointer ${FOCUS} ${
                    selectedLevel === ''
                      ? 'bg-[#1e3a8a] text-white shadow-[2px_2px_0_#0f172a]'
                      : 'bg-white text-slate-800 hover:bg-[#fcfaf5]'
                  }`}
                >
                  All Levels
                </button>
                {levels.map((level) => {
                  const active = selectedLevel === level;
                  return (
                    <button
                      key={level}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setSelectedLevel(level)}
                      className={`px-3.5 py-2.5 border-2 border-slate-900 text-xs font-extrabold uppercase tracking-wider transition cursor-pointer ${FOCUS} ${
                        active
                          ? 'bg-[#1e3a8a] text-white shadow-[2px_2px_0_#0f172a]'
                          : 'bg-white text-slate-800 hover:bg-[#fcfaf5]'
                      }`}
                    >
                      {level}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* Row 2: Specialisation Chips (wrapping cleanly) */}
          {specialisations.length > 0 && (
            <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filter by specialisation">
              <button
                type="button"
                aria-pressed={selectedSpecialisation === ''}
                onClick={() => setSelectedSpecialisation('')}
                className={`px-3 py-1.5 border-2 border-slate-900 text-xs font-bold transition cursor-pointer ${FOCUS} ${
                  selectedSpecialisation === ''
                    ? 'bg-[#f5b935] text-slate-950 shadow-[2px_2px_0_#0f172a]'
                    : 'bg-white text-slate-700 hover:bg-[#fcfaf5]'
                }`}
              >
                All Specialisations
              </button>
              {specialisations.map((spec) => {
                const active = selectedSpecialisation === spec;
                return (
                  <button
                    key={spec}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setSelectedSpecialisation(spec)}
                    className={`px-3 py-1.5 border-2 border-slate-900 text-xs font-bold transition cursor-pointer ${FOCUS} ${
                      active
                        ? 'bg-[#f5b935] text-slate-950 shadow-[2px_2px_0_#0f172a]'
                        : 'bg-white text-slate-700 hover:bg-[#fcfaf5]'
                    }`}
                  >
                    {spec}
                  </button>
                );
              })}
            </div>
          )}

          {/* Row 3: Campus Dropdown + Counter */}
          <div className="pt-3 border-t border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              {campuses.length > 0 && (
                <div>
                  <label htmlFor="campus-filter" className="sr-only">
                    Filter by campus
                  </label>
                  <select
                    id="campus-filter"
                    value={selectedCampus}
                    onChange={(e) => setSelectedCampus(e.target.value)}
                    className={`px-3.5 py-2 bg-white border-2 border-slate-900 text-xs sm:text-sm font-bold text-slate-900 cursor-pointer ${FOCUS}`}
                  >
                    <option value="">All Campuses</option>
                    {campuses.map((campus) => (
                      <option key={campus} value={campus}>
                        {campus}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={clearFilters}
                  className={`text-xs font-extrabold text-blue-700 hover:text-blue-900 hover:underline cursor-pointer ${FOCUS}`}
                >
                  Clear filters
                </button>
              )}
            </div>

            <p className="text-xs sm:text-sm text-slate-600 font-medium" role="status">
              Showing <span className="font-black text-slate-950">{filteredPrograms.length}</span> of{' '}
              <span className="font-bold text-slate-900">{programs.length}</span> programmes
            </p>
          </div>
        </section>

        {/* Programmes Grid */}
        {filteredPrograms.length === 0 ? (
          <div className="text-center py-16 px-6 bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a]">
            <p className="text-lg font-extrabold text-slate-900">No programmes match your filters.</p>
            <p className="text-sm text-slate-600 mt-1">Try a different keyword or clear your filters to view all programmes.</p>
            {hasActiveFilters && (
              <button
                type="button"
                onClick={clearFilters}
                className={`mt-5 px-5 py-2.5 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-sm font-extrabold text-slate-950 hover:bg-[#facc15] transition cursor-pointer ${FOCUS}`}
              >
                Clear Filters
              </button>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {filteredPrograms.map((program) => {
              const isFoundation = String(program.level || '').toLowerCase() === 'foundation';
              const campusText = normalizeCampusList(program.campuses).join(', ');
              return (
                <article
                  key={program.id}
                  className="bg-white border-2 border-slate-900 shadow-[4px_4px_0_#0f172a] p-6 flex flex-col justify-between hover:translate-x-[-1px] hover:translate-y-[-1px] hover:shadow-[5px_5px_0_#0f172a] transition"
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                      <span
                        className={`px-2.5 py-0.5 border border-slate-900 text-[11px] font-extrabold uppercase tracking-wider ${
                          isFoundation
                            ? 'bg-[#fef3c7] text-amber-950'
                            : 'bg-blue-50 text-blue-800'
                        }`}
                      >
                        {program.level || 'Programme'}
                      </span>
                    </div>

                    <h2 className="text-lg font-black text-slate-950 leading-snug">
                      {program.title}
                    </h2>

                    {campusText && (
                      <p className="mt-2 inline-block px-2.5 py-1 bg-[#fcfaf5] border border-slate-300 text-xs font-semibold text-slate-700">
                        {campusText}
                      </p>
                    )}

                    {program.short_description && (
                      <p className="mt-3 text-sm text-slate-600 leading-relaxed line-clamp-3">
                        {program.short_description}
                      </p>
                    )}

                    {program.specialisation && (
                      <div className="mt-4">
                        <p className="text-[10px] font-extrabold text-blue-700 uppercase tracking-wider">
                          Specialisation
                        </p>
                        <p className="text-sm font-bold text-slate-900">
                          {program.specialisation}
                        </p>
                      </div>
                    )}
                  </div>

                  <div className="mt-6 pt-4 border-t border-slate-200">
                    <a
                      href={program.link}
                      target="_blank"
                      rel="noreferrer"
                      className={`w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-sm font-extrabold text-slate-950 hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition ${FOCUS}`}
                    >
                      <span>View Programme</span>
                      <span aria-hidden="true">→</span>
                    </a>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};

export default AllPrograms;
