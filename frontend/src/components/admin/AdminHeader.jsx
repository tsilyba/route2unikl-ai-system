// frontend/src/components/admin/AdminHeader.jsx
//
// Admin top bar: mobile menu toggle, page title, and signed-in Admin profile dropdown (with Log out).
import { useEffect, useRef, useState } from 'react';
import AdminIcon from './AdminIcons';

const AdminHeader = ({ title, email, mobileNavOpen, onMenuClick, menuButtonRef, onLogout }) => {
  const [menuOpen, setMenuOpen] = useState(false);
  const dropdownRef = useRef(null);
  const triggerRef = useRef(null);
  const initial = email ? email.charAt(0).toUpperCase() : 'A';

  useEffect(() => {
    if (!menuOpen) return undefined;

    const handleClickOutside = (event) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    };
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setMenuOpen(false);
        triggerRef.current?.focus();
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [menuOpen]);

  const handleLogoutClick = () => {
    setMenuOpen(false);
    onLogout();
  };

  return (
    <header className="sticky top-0 z-20 flex h-16 min-w-0 items-center gap-2 border-b border-slate-200 bg-white px-3 sm:gap-3 sm:px-6 lg:px-8">
      <button
        type="button"
        ref={menuButtonRef}
        onClick={onMenuClick}
        aria-label="Open navigation menu"
        aria-expanded={mobileNavOpen}
        aria-controls="admin-mobile-nav"
        className="-ml-1 shrink-0 rounded-lg p-2 text-slate-600 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-blue-600 lg:hidden cursor-pointer"
      >
        <AdminIcon name="menu" className="h-6 w-6" />
      </button>

      <h1 className="min-w-0 flex-1 truncate text-base font-bold tracking-tight text-slate-900 sm:text-lg" title={title}>
        {title}
      </h1>

      <div ref={dropdownRef} className="relative shrink-0">
        <button
          type="button"
          ref={triggerRef}
          onClick={() => setMenuOpen((open) => !open)}
          aria-expanded={menuOpen}
          aria-haspopup="menu"
          aria-label="Administrator account menu"
          className="flex items-center gap-2.5 rounded-xl px-2 py-1.5 text-left transition hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-blue-600 cursor-pointer"
        >
          <div className="hidden min-w-0 text-right md:block">
            {email && (
              <p className="max-w-[14rem] truncate text-sm font-semibold text-slate-800 xl:max-w-[18rem]" title={email}>
                {email}
              </p>
            )}
            <p className="text-xs font-medium text-slate-500">Administrator</p>
          </div>
          <span
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#0f172a] text-sm font-bold text-white ring-2 ring-slate-200"
            aria-hidden="true"
          >
            {initial}
          </span>
          <svg
            className={`hidden h-4 w-4 text-slate-400 transition sm:block ${menuOpen ? 'rotate-180' : ''}`}
            viewBox="0 0 20 20"
            fill="currentColor"
            aria-hidden="true"
          >
            <path
              fillRule="evenodd"
              d="M5.23 7.21a.75.75 0 0 1 1.06.02L10 11.17l3.71-3.94a.75.75 0 1 1 1.08 1.04l-4.25 4.5a.75.75 0 0 1-1.08 0l-4.25-4.5a.75.75 0 0 1 .02-1.06Z"
              clipRule="evenodd"
            />
          </svg>
        </button>

        {menuOpen && (
          <div
            role="menu"
            aria-label="Administrator account options"
            className="absolute right-0 mt-2 w-60 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg ring-1 ring-slate-900/5"
          >
            <div className="border-b border-slate-100 px-3 py-2.5">
              <p className="truncate text-sm font-semibold text-slate-900" title={email ?? undefined}>
                {email || 'Administrator'}
              </p>
              <p className="text-xs text-slate-500">Administrator</p>
            </div>
            <div className="pt-1">
              <button
                type="button"
                role="menuitem"
                onClick={handleLogoutClick}
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-semibold text-red-600 transition hover:bg-red-50 focus-visible:outline-2 focus-visible:outline-red-600 cursor-pointer"
              >
                <AdminIcon name="logout" className="h-4 w-4" />
                <span>Log out</span>
              </button>
            </div>
          </div>
        )}
      </div>
    </header>
  );
};

export default AdminHeader;
