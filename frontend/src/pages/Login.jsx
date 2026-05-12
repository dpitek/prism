import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';

export default function Login() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const { data } = await axios.post('/auth/login', { username, password });
      localStorage.setItem('prism_token', data.access_token);
      localStorage.setItem('prism_user', data.username);
      // Redirect to setup wizard on first login, otherwise go to dashboard
      navigate(data.setup_required ? '/setup' : '/');
    } catch (err) {
      setError(err.response?.data?.detail || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-surface flex items-center justify-center px-4">
      <div className="w-full max-w-sm">
        {/* Logo */}
        <div className="flex items-center gap-3 mb-10 justify-center">
          <div className="w-10 h-10 bg-accent rounded-xl flex items-center justify-center">
            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2">
              <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" />
            </svg>
          </div>
          <div>
            <div className="text-white font-bold text-xl tracking-tight">Prism</div>
            <div className="text-white/40 text-xs font-medium tracking-widest uppercase">Platform Intelligence</div>
          </div>
        </div>

        {/* Card */}
        <div className="bg-card border border-white/[0.07] rounded-2xl p-8">
          <h1 className="text-white font-semibold text-lg mb-1">Sign in</h1>
          <p className="text-white/40 text-sm mb-6">Enter your admin credentials to continue.</p>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-white/60 text-xs font-medium mb-1.5 uppercase tracking-wider">
                Username
              </label>
              <input
                type="text"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="w-full bg-white/[0.05] border border-white/[0.1] rounded-lg px-3.5 py-2.5 text-white text-sm placeholder-white/20 focus:outline-none focus:border-accent/60 focus:ring-1 focus:ring-accent/30 transition"
                placeholder="admin"
                required
              />
            </div>

            <div>
              <label className="block text-white/60 text-xs font-medium mb-1.5 uppercase tracking-wider">
                Password
              </label>
              <input
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full bg-white/[0.05] border border-white/[0.1] rounded-lg px-3.5 py-2.5 text-white text-sm placeholder-white/20 focus:outline-none focus:border-accent/60 focus:ring-1 focus:ring-accent/30 transition"
                placeholder="••••••••••••"
                required
              />
            </div>

            {error && (
              <div className="bg-red-500/10 border border-red-500/20 rounded-lg px-3.5 py-2.5 text-red-400 text-sm">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-accent hover:bg-accent/90 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold text-sm py-2.5 rounded-lg transition-colors mt-2"
            >
              {loading ? 'Signing in…' : 'Sign in'}
            </button>
          </form>
        </div>

        <p className="text-center text-white/20 text-xs mt-6">
          Prism v1.0-alpha — credentials set during{' '}
          <code className="font-mono text-white/30">./setup.sh</code>
        </p>
      </div>
    </div>
  );
}
