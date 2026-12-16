import { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { auth } from '../firebase';

// Site navigation. From the sm breakpoint the links sit in one row (as before); on narrow screens they move into a
// compact menu opened by an accessible button (aria-expanded / aria-controls; closes on Escape and when a link is used).
const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2';

const Header = () => {
  const [user, setUser] = useState(null); // Track if user is logged in
  const [menuOpen, setMenuOpen] = useState(false);
  const navigate = useNavigate();

  // Listen for Auth changes
  useEffect(() => {
    const unsubscribe = auth.onAuthStateChanged((currentUser) => {
      setUser(currentUser);
    });
    return () => unsubscribe();
  }, []);

  // Close the mobile menu on Escape (each menu link closes it when followed).
  useEffect(() => {
    if (!menuOpen) return undefined;
    const onKey = (event) => {
      if (event.key === 'Escape') setMenuOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [menuOpen]);

  const handleLogout = () => {
    setMenuOpen(false);
    const confirmLogout = window.confirm("Are you sure you want to log out?");

    if (confirmLogout) {
      auth.signOut().then(() => navigate('/'));
    }
  };

  const link = `text-gray-600 hover:text-blue-600 rounded ${FOCUS}`;
  const mobileLink = `block w-full text-left px-4 py-3 rounded-xl font-semibold text-gray-700 hover:bg-gray-50 ${FOCUS}`;

  return (
    <nav className="bg-white shadow-sm px-4 sm:px-6 py-3 sm:py-4 relative" aria-label="Main">
      <div className="flex justify-between items-center gap-4">
        <Link to="/" className={`text-lg sm:text-xl font-bold text-blue-600 shrink-0 rounded ${FOCUS}`}>
          Route2UniKL
        </Link>

        <div className="hidden sm:flex items-center gap-6">
          {/* Links shown to EVERYONE */}
          <Link to="/all-programs" className={link}>Programs</Link>

          {/* 1. If USER is logged in, show these */}
          {user ? (
            <>
              <Link to="/announcements" className={link}>Announcements</Link>
              <Link to="/profile" className={link}>Profile</Link>
              <button
                type="button"
                onClick={handleLogout}
                className={`px-4 py-2 text-red-600 rounded-xl font-bold hover:text-red-700 transition cursor-pointer ${FOCUS}`}
              >
                Logout
              </button>
            </>
          ) : (
            <Link
              to="/login"
              className={`px-5 py-2 text-blue-600 rounded-xl font-bold hover:text-blue-700 transition ${FOCUS}`}
            >
              Login
            </Link>
          )}
        </div>

        <button
          type="button"
          className={`sm:hidden inline-flex items-center gap-2 px-3 py-2 rounded-xl border border-gray-200 text-sm font-bold text-gray-700 ${FOCUS}`}
          aria-expanded={menuOpen}
          aria-controls="mobile-menu"
          onClick={() => setMenuOpen((open) => !open)}
        >
          <span aria-hidden="true" className="text-base leading-none">{menuOpen ? '✕' : '☰'}</span>
          <span>Menu</span>
        </button>
      </div>

      {menuOpen && (
        <div id="mobile-menu" className="sm:hidden mt-3 border-t border-gray-100 pt-2 flex flex-col gap-1">
          <Link to="/all-programs" className={mobileLink} onClick={() => setMenuOpen(false)}>Programs</Link>
          {user ? (
            <>
              <Link to="/announcements" className={mobileLink} onClick={() => setMenuOpen(false)}>Announcements</Link>
              <Link to="/profile" className={mobileLink} onClick={() => setMenuOpen(false)}>Profile</Link>
              <button type="button" onClick={handleLogout} className={`${mobileLink} text-red-600`}>Logout</button>
            </>
          ) : (
            <Link to="/login" className={`${mobileLink} text-blue-600`} onClick={() => setMenuOpen(false)}>Login</Link>
          )}
        </div>
      )}
    </nav>
  );
};

export default Header;
