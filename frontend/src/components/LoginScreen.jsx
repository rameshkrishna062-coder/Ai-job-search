import React, { useState } from 'react';
import { Lock, ShieldCheck } from 'lucide-react';
import { api } from '../api';

export default function LoginScreen({ onSuccess, configMissing }) {
  const [email, setEmail] = useState('rameshkrishna062@gmail.com');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await api.login(email, password);
      onSuccess();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-[var(--bg-page)]">
      <div className="jobick-card w-full max-w-md p-7 space-y-6">
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-2xl bg-[#6C5CE7] text-white font-extrabold flex items-center justify-center shadow-md">
            AI
          </div>
          <div>
            <h1 className="text-lg font-extrabold text-[var(--text-main)]">AI Job Search Platform</h1>
            <p className="text-xs text-[var(--text-secondary)]">Authorised Private Access — Ramesh Krishna</p>
          </div>
        </div>

        {configMissing && (
          <div className="p-3 rounded-xl bg-[#E85D75]/10 border border-[#E85D75]/30 text-xs text-[#E85D75]">
            Server authentication is enabled, but <code>DASHBOARD_PASSWORD_HASH</code> is not configured in environment secrets yet.
          </div>
        )}

        {error && (
          <div className="p-3 rounded-xl bg-[#E85D75]/10 border border-[#E85D75]/30 text-xs text-[#E85D75]">
            {error}
          </div>
        )}

        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1.5">
              Authorised Account Email
            </label>
            <input
              required
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="jobick-input w-full h-11 px-3.5 text-xs"
            />
          </div>

          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1.5">
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-[var(--text-secondary)] absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                required
                type="password"
                placeholder="Enter your dashboard password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="jobick-input w-full h-11 pl-10 pr-3.5 text-xs"
              />
            </div>
          </div>

          <button
            disabled={busy}
            type="submit"
            className="w-full h-11 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] disabled:opacity-50 text-xs font-bold text-white inline-flex items-center justify-center gap-2 cursor-pointer"
          >
            <ShieldCheck className="w-4 h-4" />
            {busy ? 'Signing In...' : 'Sign In to Dashboard'}
          </button>
        </form>

        <div className="pt-3 border-t border-[var(--border-color)] text-[11px] text-[var(--text-secondary)] text-center">
          Protected by PBKDF2-SHA256 &amp; HttpOnly HMAC Session Cookies • System starts in STANDBY MODE
        </div>
      </div>
    </div>
  );
}
