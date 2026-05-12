import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';

function PasswordStrength({ password }) {
  if (!password) return null;
  const hasLength = password.length >= 8;
  const hasSpecial = /[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(password);
  const hasUpper = /[A-Z]/.test(password);
  const hasNumber = /[0-9]/.test(password);
  const score = [hasLength, hasSpecial, hasUpper, hasNumber].filter(Boolean).length;
  const label = ['', 'Weak', 'Fair', 'Good', 'Strong'][score];
  const colors = ['', 'bg-red-500', 'bg-orange-400', 'bg-yellow-400', 'bg-green-500'];

  return (
    <div className="mt-2">
      <div className="flex gap-1 mb-1">
        {[1, 2, 3, 4].map(i => (
          <div key={i} className={`h-1 flex-1 rounded-full transition-colors ${i <= score ? colors[score] : 'bg-white/10'}`} />
        ))}
      </div>
      <div className="text-xs text-white/40 flex gap-3">
        <span className={hasLength ? 'text-green-400' : ''}>8+ chars</span>
        <span className={hasSpecial ? 'text-green-400' : ''}>Special char</span>
        <span className={hasUpper ? 'text-green-400' : ''}>Uppercase</span>
        <span className={hasNumber ? 'text-green-400' : ''}>Number</span>
      </div>
    </div>
  );
}

export default function SetupWizard() {
  const navigate = useNavigate();
  const currentUser = localStorage.getItem('prism_user') || 'admin';

  const [form, setForm] = useState({
    new_username: '',
    new_password: '',
    confirm_password: '',
    email: '',
    title: '',
  });
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [loading, setLoading] = useState(false);

  const set = (key) => (e) => setForm(f => ({ ...f, [key]: e.target.value }));

  const validate = () => {
    const errs = {};
    if (!form.new_username || form.new_username.length < 3)
      errs.new_username = 'Username must be at least 3 characters';
    if (!/^[a-zA-Z0-9_.-]+$/.test(form.new_username))
      errs.new_username = 'Only letters, numbers, _ . - allowed';
    if (!form.email || !form.email.includes('@'))
      errs.email = 'Valid email required';
    if (!form.title || form.title.trim().length < 2)
      errs.title = 'Title / role is required';
    if (form.new_password.length < 8)
      errs.new_password = 'At least 8 characters required';
    if (!/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(form.new_password))
      errs.new_password = 'Must include at least one special character';
    if (form.new_password !== form.confirm_password)
      errs.confirm_password = 'Passwords do not match';
    return errs;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setServerError('');
    const errs = validate();
    if (Object.keys(errs).length > 0) {
      setErrors(errs);
      return;
    }
    setErrors({});
    setLoading(true);

    try {
      const token = localStorage.getItem('prism_token');
      const { data } = await axios.post('/auth/setup', form, {
        headers: { Authorization: `Bearer ${token}` },
      });
      localStorage.setItem('prism_token', data.access_token);
      localStorage.setItem('prism_user', data.username);
      navigate('/');
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (Array.isArray(detail)) {
        setServerError(detail.map(d => d.msg).join('; '));
      } else {
        setServerError(detail || 'Setup failed — please try again');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-surface flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="flex items-center gap-3 mb-8 justify-center">
          <div className="w-10 h-10 bg-accent rounded-xl flex items-center justify-center">
            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2">
              <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" />
            </svg>
          </div>
          <div>
            <div className="text-white font-bold text-xl tracking-tight">Prism</div>
            <div className="text-white/40 text-xs font-medium tracking-widest uppercase">First Time Setup</div>
          </div>
        </div>

        {/* Banner */}
        <div className="bg-accent/10 border border-accent/20 rounded-xl px-4 py-3 mb-6 text-sm text-accent/90">
          <div className="font-semibold mb-0.5">Welcome, {currentUser} — let's set up your account.</div>
          <div className="text-accent/60 text-xs">
            The temporary credentials have been replaced. Set a secure password and complete your profile.
          </div>
        </div>

        {/* Card */}
        <div className="bg-card border border-white/[0.07] rounded-2xl p-8">
          <form onSubmit={handleSubmit} className="space-y-5">

            {/* Username */}
            <div>
              <label className="block text-white/60 text-xs font-medium mb-1.5 uppercase tracking-wider">
                Username
              </label>
              <input
                type="text"
                autoComplete="username"
                value={form.new_username}
                onChange={set('new_username')}
                className={`w-full bg-white/[0.05] border ${errors.new_username ? 'border-red-500/50' : 'border-white/[0.1]'} rounded-lg px-3.5 py-2.5 text-white text-sm placeholder-white/20 focus:outline-none focus:border-accent/60 focus:ring-1 focus:ring-accent/30 transition`}
                placeholder="yourname"
              />
              {errors.new_username && <p className="text-red-400 text-xs mt-1">{errors.new_username}</p>}
            </div>

            {/* Email */}
            <div>
              <label className="block text-white/60 text-xs font-medium mb-1.5 uppercase tracking-wider">
                Email Address
              </label>
              <input
                type="email"
                autoComplete="email"
                value={form.email}
                onChange={set('email')}
                className={`w-full bg-white/[0.05] border ${errors.email ? 'border-red-500/50' : 'border-white/[0.1]'} rounded-lg px-3.5 py-2.5 text-white text-sm placeholder-white/20 focus:outline-none focus:border-accent/60 focus:ring-1 focus:ring-accent/30 transition`}
                placeholder="you@company.com"
              />
              {errors.email && <p className="text-red-400 text-xs mt-1">{errors.email}</p>}
            </div>

            {/* Title */}
            <div>
              <label className="block text-white/60 text-xs font-medium mb-1.5 uppercase tracking-wider">
                Title / Role
              </label>
              <input
                type="text"
                value={form.title}
                onChange={set('title')}
                className={`w-full bg-white/[0.05] border ${errors.title ? 'border-red-500/50' : 'border-white/[0.1]'} rounded-lg px-3.5 py-2.5 text-white text-sm placeholder-white/20 focus:outline-none focus:border-accent/60 focus:ring-1 focus:ring-accent/30 transition`}
                placeholder="e.g. Platform Engineer, ServiceNow Admin"
              />
              {errors.title && <p className="text-red-400 text-xs mt-1">{errors.title}</p>}
            </div>

            <div className="border-t border-white/[0.07] pt-5">
              <div className="text-white/40 text-xs mb-4 uppercase tracking-wider font-medium">Set Password</div>

              {/* New Password */}
              <div className="mb-4">
                <label className="block text-white/60 text-xs font-medium mb-1.5 uppercase tracking-wider">
                  New Password
                </label>
                <input
                  type="password"
                  autoComplete="new-password"
                  value={form.new_password}
                  onChange={set('new_password')}
                  className={`w-full bg-white/[0.05] border ${errors.new_password ? 'border-red-500/50' : 'border-white/[0.1]'} rounded-lg px-3.5 py-2.5 text-white text-sm placeholder-white/20 focus:outline-none focus:border-accent/60 focus:ring-1 focus:ring-accent/30 transition`}
                  placeholder="••••••••••••"
                />
                {errors.new_password
                  ? <p className="text-red-400 text-xs mt-1">{errors.new_password}</p>
                  : <PasswordStrength password={form.new_password} />
                }
              </div>

              {/* Confirm Password */}
              <div>
                <label className="block text-white/60 text-xs font-medium mb-1.5 uppercase tracking-wider">
                  Confirm Password
                </label>
                <input
                  type="password"
                  autoComplete="new-password"
                  value={form.confirm_password}
                  onChange={set('confirm_password')}
                  className={`w-full bg-white/[0.05] border ${errors.confirm_password ? 'border-red-500/50' : 'border-white/[0.1]'} rounded-lg px-3.5 py-2.5 text-white text-sm placeholder-white/20 focus:outline-none focus:border-accent/60 focus:ring-1 focus:ring-accent/30 transition`}
                  placeholder="••••••••••••"
                />
                {errors.confirm_password && <p className="text-red-400 text-xs mt-1">{errors.confirm_password}</p>}
              </div>
            </div>

            {/* Group badge — always admin for first user */}
            <div className="flex items-center gap-2 bg-white/[0.03] border border-white/[0.06] rounded-lg px-3.5 py-2.5">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-4 h-4 text-accent/70 flex-shrink-0">
                <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" />
                <path d="M23 21v-2a4 4 0 0 0-3-3.87" /><path d="M16 3.13a4 4 0 0 1 0 7.75" />
              </svg>
              <span className="text-white/50 text-xs">You will be added to the <span className="text-white/80 font-medium">Admin</span> group with full access.</span>
            </div>

            {serverError && (
              <div className="bg-red-500/10 border border-red-500/20 rounded-lg px-3.5 py-2.5 text-red-400 text-sm">
                {serverError}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-accent hover:bg-accent/90 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold text-sm py-2.5 rounded-lg transition-colors"
            >
              {loading ? 'Creating account…' : 'Complete Setup'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
