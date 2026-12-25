//frontend/src/pages/auth/forgotpassword.jsx

import { useState } from 'react';
import { Link } from 'react-router-dom';
import { sendPasswordResetEmail } from 'firebase/auth';
import { auth } from '../../firebase';

const ForgotPassword = () => {
  const [email, setEmail] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const handleResetPassword = async (e) => {
    e.preventDefault();
    setMessage('');
    setError('');

    try {
      // This is the magic Firebase function
      await sendPasswordResetEmail(auth, email);
      setMessage('Password reset email sent! Check your inbox (and spam folder).');
    } catch (err) {
      console.error("Error resetting password:", err);
      // Make Firebase errors a bit more user-friendly
      if (err.code === 'auth/user-not-found') {
        setError("We couldn't find an account with that email.");
      } else {
        setError("Failed to send reset email. Please try again.");
      }
    }
  };

  return (
    <div
      className="flex items-center justify-center min-h-[calc(100vh-8rem)] bg-[#fcfaf5] px-4 py-12 text-slate-900"
      style={{
        backgroundImage: 'radial-gradient(rgba(15, 23, 42, 0.12) 1px, transparent 1px)',
        backgroundSize: '20px 20px',
      }}
    >
      <div className="p-6 sm:p-8 bg-white border-2 border-slate-900 shadow-[6px_6px_0_#0f172a] w-full max-w-md">
        <div className="text-center mb-6">
          <span className="font-pixel-tag inline-flex items-center px-3 py-1 bg-blue-50 border border-slate-900 text-blue-800 text-[11px] font-bold uppercase tracking-wide">
            Recovery
          </span>
          <h2 className="mt-3 text-3xl font-black tracking-tight text-slate-950">Reset Password</h2>
          <p className="mt-1.5 text-sm text-slate-600">
            Enter your email address and we will send you a link to reset your password.
          </p>
        </div>

        {/* Success Message Banner */}
        {message && (
          <div role="status" className="mb-4 p-3 bg-emerald-50 border-2 border-emerald-700 text-emerald-900 text-sm font-semibold">
            {message}
          </div>
        )}

        {/* Error Message Banner */}
        {error && (
          <div role="alert" className="mb-4 p-3 bg-red-50 border-2 border-red-700 text-red-800 text-sm font-semibold">
            {error}
          </div>
        )}

        <form onSubmit={handleResetPassword} className="space-y-4">
          <div>
            <label htmlFor="reset-email" className="block text-xs font-extrabold uppercase tracking-wider text-slate-700 mb-1.5">
              Email Address
            </label>
            <input
              id="reset-email"
              type="email"
              required
              autoComplete="email"
              className="w-full px-4 py-3 bg-[#fcfaf5] border-2 border-slate-900 text-slate-900 placeholder:text-slate-400 focus:bg-white focus:border-blue-700 focus:ring-2 focus:ring-blue-600/20 outline-none transition"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <button
            type="submit"
            className="w-full py-3.5 bg-[#f5b935] border-2 border-slate-900 shadow-[3px_3px_0_#0f172a] text-sm font-extrabold uppercase tracking-wider text-slate-950 hover:bg-[#facc15] hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[2px_2px_0_#0f172a] transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2"
          >
            Send Reset Link
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-slate-200 text-center text-slate-600">
          <p className="text-sm">
            Remembered your password?{' '}
            <Link to="/login" className="text-blue-700 hover:text-blue-900 hover:underline font-extrabold">
              Log in here
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

export default ForgotPassword;