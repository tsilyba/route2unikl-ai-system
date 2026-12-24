import { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { auth } from '../firebase';
import avatarCatalog from '../assets/avatars/avatars.json';
import aviatorImg from '../assets/avatars/aviator.jpeg';
import digitalCreatorImg from '../assets/avatars/digital_creator.jpeg';
import engineerImg from '../assets/avatars/engineer.jpeg';
import futureMedicImg from '../assets/avatars/future_medic.jpeg';
import labScientistImg from '../assets/avatars/lab_scientist.jpeg';
import marinerImg from '../assets/avatars/mariner.jpeg';
import strategistImg from '../assets/avatars/strategist.jpeg';
import techBuilderImg from '../assets/avatars/tech_builder.jpeg';

const AVATAR_IMAGES = {
  aviator: aviatorImg,
  digital_creator: digitalCreatorImg,
  engineer: engineerImg,
  future_medic: futureMedicImg,
  lab_scientist: labScientistImg,
  mariner: marinerImg,
  strategist: strategistImg,
  tech_builder: techBuilderImg,
};

const readAvatarSrc = (uid) => {
  if (!uid) return '';
  try {
    const id = window.localStorage.getItem(`route2unikl:avatar:${uid}`) || '';
    const exists = avatarCatalog.some((entry) => entry.id === id);
    return exists && AVATAR_IMAGES[id] ? AVATAR_IMAGES[id] : '';
  } catch {
    return '';
  }
};

// Site navigation. From the sm breakpoint the links sit in one row (as before); on narrow screens they move into a
// compact menu opened by an accessible button (aria-expanded / aria-controls; closes on Escape and when a link is used).
const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2';

const Header = () => {
  const [user, setUser] = useState(null); // Track if user is logged in
  const [avatarSrc, setAvatarSrc] = useState('');
  const [menuOpen, setMenuOpen] = useState(false);
  const navigate = useNavigate();

  // Listen for Auth changes
  useEffect(() => {
    const unsubscribe = auth.onAuthStateChanged((currentUser) => {
      setUser(currentUser);
      setAvatarSrc(currentUser ? readAvatarSrc(currentUser.uid) : '');
    });
    return () => unsubscribe();
  }, []);

  // Keep avatar thumbnail fresh when changed in another tab
  useEffect(() => {
    if (!user) return undefined;
    const onStorage = (event) => {
      if (event.key === `route2unikl:avatar:${user.uid}`) {
        setAvatarSrc(readAvatarSrc(user.uid));
      }
    };
    window.addEventListener('storage', onStorage);
    return () => window.removeEventListener('storage', onStorage);
  }, [user]);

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

  const link = `text-sm font-bold text-slate-700 hover:text-blue-700 px-1 py-1 transition ${FOCUS}`;
  const mobileLink = `block w-full text-left px-4 py-3 font-bold text-slate-800 border border-transparent hover:border-slate-900 hover:bg-white transition ${FOCUS}`;

  return (
    <nav className="bg-[#fcfaf5] border-b-2 border-slate-900 px-4 sm:px-6 py-3 relative" aria-label="Main">
      <div className="max-w-6xl mx-auto flex justify-between items-center gap-4">
        <Link to="/" className={`inline-flex items-center gap-2 shrink-0 ${FOCUS}`}>
          <span className="h-8 w-8 bg-[#f5b935] border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] flex items-center justify-center text-xs font-black text-slate-950" aria-hidden="true">
            R2
          </span>
          <span className="text-lg sm:text-xl font-black tracking-tight text-slate-950">
            Route2UniKL
          </span>
          <span className="font-pixel-tag hidden xs:inline-flex px-1.5 py-0.5 text-[10px] font-bold bg-blue-50 border border-slate-900 text-blue-700 uppercase">
            Edu
          </span>
        </Link>

        <div className="hidden sm:flex items-center gap-5">
          {/* Links shown to EVERYONE */}
          <Link to="/all-programs" className={link}>Programs</Link>

          {/* 1. If USER is logged in, show these */}
          {user ? (
            <>
              <Link to="/announcements" className={link}>Announcements</Link>
              <Link
                to="/profile"
                className={`inline-flex items-center gap-2 px-3 py-1.5 bg-white border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] text-sm font-extrabold text-slate-900 hover:bg-[#fef3c7] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[1px_1px_0_#0f172a] transition ${FOCUS}`}
              >
                {avatarSrc && (
                  <img
                    src={avatarSrc}
                    alt=""
                    className="h-5 w-5 object-cover border border-slate-900 bg-slate-100"
                  />
                )}
                <span>Profile</span>
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                className={`px-3 py-1.5 text-sm font-extrabold text-red-700 hover:text-red-900 transition cursor-pointer ${FOCUS}`}
              >
                Logout
              </button>
            </>
          ) : (
            <Link
              to="/login"
              className={`px-5 py-2 bg-[#f5b935] border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] text-sm font-extrabold text-slate-950 hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[1px_1px_0_#0f172a] transition ${FOCUS}`}
            >
              Login
            </Link>
          )}
        </div>

        <button
          type="button"
          className={`sm:hidden inline-flex items-center gap-2 px-3 py-2 bg-white border-2 border-slate-900 shadow-[2px_2px_0_#0f172a] text-sm font-extrabold text-slate-900 ${FOCUS}`}
          aria-expanded={menuOpen}
          aria-controls="mobile-menu"
          onClick={() => setMenuOpen((open) => !open)}
        >
          <span aria-hidden="true" className="text-base leading-none">{menuOpen ? '✕' : '☰'}</span>
          <span>Menu</span>
        </button>
      </div>

      {menuOpen && (
        <div id="mobile-menu" className="sm:hidden mt-3 border-t-2 border-slate-900 pt-2 flex flex-col gap-1">
          <Link to="/all-programs" className={mobileLink} onClick={() => setMenuOpen(false)}>Programs</Link>
          {user ? (
            <>
              <Link to="/announcements" className={mobileLink} onClick={() => setMenuOpen(false)}>Announcements</Link>
              <Link to="/profile" className={mobileLink} onClick={() => setMenuOpen(false)}>Profile</Link>
              <button type="button" onClick={handleLogout} className={`${mobileLink} text-red-700`}>Logout</button>
            </>
          ) : (
            <Link to="/login" className={`${mobileLink} text-blue-700`} onClick={() => setMenuOpen(false)}>Login</Link>
          )}
        </div>
      )}
    </nav>
  );
};

export default Header;
