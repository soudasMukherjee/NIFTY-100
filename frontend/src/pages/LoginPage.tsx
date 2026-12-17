import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { useApp } from '../context/AppContext';

declare global {
  interface Window {
    google?: any;
  }
}

export const LoginPage: React.FC = () => {
  const { setUser, refreshCompanies, refreshUserCollections } = useApp();
  const navigate = useNavigate();

  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [googleHint, setGoogleHint] = useState(false);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const cfg = await api.getAuthConfig();
        if (!active) return;
        if (!cfg.google_enabled || !cfg.google_client_id) {
          setGoogleHint(true);
          return;
        }
        const tryInit = () => {
          if (!active) return;
          if (window.google?.accounts?.id) {
            window.google.accounts.id.initialize({
              client_id: cfg.google_client_id,
              callback: async (res: { credential: string }) => {
                setError(null);
                try {
                  const data = await api.googleLogin(res.credential);
                  setUser(data.user);
                  await Promise.all([refreshCompanies(), refreshUserCollections()]);
                  navigate('/');
                } catch (err: any) {
                  setError(err.message || 'Google Sign-In failed');
                }
              },
            });
            const slot = document.getElementById('google-btn-slot');
            if (slot) {
              window.google.accounts.id.renderButton(slot, {
                theme: 'filled_black',
                size: 'large',
                width: 360,
                text: 'continue_with',
              });
            }
          } else {
            setTimeout(tryInit, 150);
          }
        };
        tryInit();
      } catch {
        // ignore
      }
    })();
    return () => {
      active = false;
    };
  }, [navigate, refreshCompanies, refreshUserCollections, setUser]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const data =
        mode === 'register'
          ? await api.register(email, fullName, password)
          : await api.login(email, password);
      setUser(data.user);
      await Promise.all([refreshCompanies(), refreshUserCollections()]);
      navigate('/');
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#0b0f17] text-slate-100 px-4">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center space-y-1.5">
          <div className="inline-flex items-center justify-center w-11 h-11 rounded bg-emerald-600 text-white font-bold text-lg">
            N1
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white">NIFTY 100 – Financial Intelligence</h1>
          <p className="text-xs text-slate-400">Sign in to access financial statements, screeners & your research basket</p>
        </div>

        <div className="bg-[#111724] border border-slate-800 rounded-lg p-6 space-y-5 shadow-2xl">
          <div className="grid grid-cols-2 bg-[#0b0f17] p-1 rounded border border-slate-800">
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setError(null);
              }}
              className={`py-2 text-xs font-semibold rounded transition ${
                mode === 'login' ? 'bg-slate-800 text-emerald-400' : 'text-slate-400 hover:text-white'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('register');
                setError(null);
              }}
              className={`py-2 text-xs font-semibold rounded transition ${
                mode === 'register' ? 'bg-slate-800 text-emerald-400' : 'text-slate-400 hover:text-white'
              }`}
            >
              Create Account
            </button>
          </div>

          {error && (
            <div className="rounded bg-rose-500/10 border border-rose-500/40 px-3 py-2 text-xs text-rose-300">
              {error}
            </div>
          )}

          <div className="space-y-2">
            <div id="google-btn-slot" className="flex justify-center" />
            {googleHint && (
              <div className="rounded bg-amber-500/10 border border-amber-500/30 px-3 py-2 text-[11px] font-mono text-amber-300">
                Set GOOGLE_CLIENT_ID in .env to enable Google Sign-In.
              </div>
            )}
          </div>

          <div className="relative flex items-center">
            <div className="flex-grow border-t border-slate-800" />
            <span className="px-3 text-[10px] font-mono uppercase text-slate-500">or with email</span>
            <div className="flex-grow border-t border-slate-800" />
          </div>

          <form onSubmit={handleSubmit} className="space-y-3.5">
            {mode === 'register' && (
              <div>
                <label className="block text-[11px] font-mono uppercase text-slate-400 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={e => setFullName(e.target.value)}
                  placeholder="Your Name"
                  className="w-full bg-[#0b0f17] border border-slate-700 focus:border-emerald-500 rounded px-3 py-2 text-sm text-white focus:outline-none"
                />
              </div>
            )}

            <div>
              <label className="block text-[11px] font-mono uppercase text-slate-400 mb-1">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full bg-[#0b0f17] border border-slate-700 focus:border-emerald-500 rounded px-3 py-2 text-sm text-white focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-[11px] font-mono uppercase text-slate-400 mb-1">Password</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full bg-[#0b0f17] border border-slate-700 focus:border-emerald-500 rounded px-3 py-2 text-sm text-white focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm transition disabled:opacity-50"
            >
              {loading ? 'Please wait...' : mode === 'register' ? 'Create Account' : 'Sign In'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
