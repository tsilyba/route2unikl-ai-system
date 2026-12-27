// frontend/src/components/Footer.jsx

const Footer = () => {
  return (
    <footer className="bg-[#fcfaf5] border-t-2 border-slate-900 py-5 px-4 sm:px-6 mt-auto">
      <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2 text-center sm:text-left">
        <p className="text-sm text-slate-600">
          <span className="font-black text-slate-950">Route2UniKL</span>
          <span className="mx-2 text-slate-400" aria-hidden="true">·</span>
          <span className="font-medium">Smart Academic Pathway System</span>
        </p>
        <p className="text-xs sm:text-sm text-slate-500 font-medium">
          © 2026 Route2UniKL FYP Prototype · Designed for Form 4, Form 5 &amp; SPM Leavers
        </p>
      </div>
    </footer>
  );
};

// VITE IS LOOKING FOR THIS EXACT LINE:
export default Footer;
