import { useState, type FormEvent } from 'react';
import { Link, useRouter } from '../../app/router';
import { useToast } from '../../app/toast';
import { EyeIcon, EyeOffIcon, ShieldCheckIcon, SparkleIcon } from '../../components/ui/Icons';
import { BrandLogo, Button, Input } from '../../components/ui/Primitives';
import { ApiError } from '../../services/api';
import { useAuth } from './AuthContext';

function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer: React.ReactNode;
}) {
  return (
    <div className="mx-auto grid min-h-[calc(100vh-4rem)] max-w-[1280px] items-center gap-10 px-4 py-10 sm:px-6 lg:grid-cols-12 lg:px-8">
      <div className="mx-auto w-full max-w-md lg:col-span-5">
        <Link to="/" className="inline-block">
          <BrandLogo />
        </Link>
        <h1 className="mt-8 text-3xl font-extrabold tracking-tight text-[var(--ink)] sm:text-4xl">
          {title}
        </h1>
        <div className="mt-1 h-1 w-10 rounded-full bg-[#FF5200]" />
        <p className="mt-3 text-sm text-[var(--ink-muted)]">{subtitle}</p>
        <div className="mt-7 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-[var(--shadow-sm)] sm:p-7">
          {children}
        </div>
        <div className="mt-5 text-center text-sm text-[var(--ink-secondary)]">{footer}</div>
      </div>

      <div className="hidden lg:col-span-7 lg:block">
        <div className="relative overflow-hidden rounded-[32px] border border-[var(--border-strong)] shadow-[var(--shadow-lg)]">
          <img
            src="/images/cuisine-north-indian.jpg"
            alt="Warm editorial table of North Indian curries and blistered naan"
            className="aspect-[4/3] w-full object-cover"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/15 to-transparent" />
          <div className="absolute right-8 bottom-8 left-8 text-white">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 font-mono text-[11px] uppercase tracking-wider backdrop-blur">
              <SparkleIcon className="h-3.5 w-3.5 text-[#f0b13b]" />
              Dietary-first ordering
            </span>
            <p className="font-display mt-3 max-w-lg text-2xl font-medium leading-snug">
              Save your vegetarian, Jain, eggetarian, or allergen profile once—every menu and Genie
              suggestion respects it automatically.
            </p>
            <p className="mt-3 inline-flex items-center gap-1.5 text-xs text-white/75">
              <ShieldCheckIcon className="h-4 w-4 text-[#38b073]" />
              Argon2id password hashing · HS256 JWT sessions · Authoritative backend checks
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

export function LoginPage() {
  const { login } = useAuth();
  const { navigate } = useRouter();
  const { push } = useToast();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!email.trim() || !password) {
      setError('Please enter your email and password.');
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      push({ tone: 'success', title: 'Welcome back!' });
      navigate('/explore');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to sign in.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Sign in to access your saved addresses, dietary profile, cart, and Genie."
      footer={
        <>
          New to Twiggy Genie?{' '}
          <Link to="/register" className="font-semibold text-[var(--brand)] hover:underline">
            Create an account
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {error && (
          <div
            role="alert"
            className="rounded-xl border border-[var(--danger)]/25 bg-[var(--danger-soft)] px-3.5 py-2.5 text-xs font-medium text-[var(--danger)]"
          >
            {error}
          </div>
        )}
        <div>
          <label htmlFor="login-email" className="mb-1.5 block text-xs font-semibold text-[var(--ink)]">
            Email address
          </label>
          <Input
            id="login-email"
            type="email"
            autoComplete="email"
            required
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="login-password" className="mb-1.5 block text-xs font-semibold text-[var(--ink)]">
            Password
          </label>
          <div className="relative">
            <Input
              id="login-password"
              type={showPw ? 'text' : 'password'}
              autoComplete="current-password"
              required
              placeholder="Enter your password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="pr-10"
            />
            <button
              type="button"
              onClick={() => setShowPw((v) => !v)}
              aria-label={showPw ? 'Hide password' : 'Show password'}
              className="absolute inset-y-0 right-2 flex items-center px-1.5 text-[var(--ink-muted)] hover:text-[var(--ink)]"
            >
              {showPw ? <EyeOffIcon className="h-4 w-4" /> : <EyeIcon className="h-4 w-4" />}
            </button>
          </div>
        </div>
        <Button type="submit" size="lg" className="w-full" disabled={submitting}>
          {submitting ? 'Signing in...' : 'Sign in'}
        </Button>
      </form>
    </AuthShell>
  );
}

export function RegisterPage() {
  const { register } = useAuth();
  const { navigate } = useRouter();
  const { push } = useToast();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPw, setConfirmPw] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!fullName.trim()) return setError('Full name is required.');
    if (!email.trim() || !email.includes('@')) return setError('Enter a valid email address.');
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      return setError('Password must be at least 8 characters with letters and numbers.');
    }
    if (password !== confirmPw) return setError('Passwords do not match.');

    setSubmitting(true);
    try {
      await register(fullName.trim(), email.trim(), password);
      push({
        tone: 'success',
        title: 'Account created!',
        description: 'Set your dietary preferences and address anytime in Profile.',
      });
      navigate('/profile');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to create account.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      title="Create your account"
      subtitle="Join Twiggy Genie for personalized, allergen-aware AI food ordering."
      footer={
        <>
          Already have an account?{' '}
          <Link to="/login" className="font-semibold text-[var(--brand)] hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {error && (
          <div
            role="alert"
            className="rounded-xl border border-[var(--danger)]/25 bg-[var(--danger-soft)] px-3.5 py-2.5 text-xs font-medium text-[var(--danger)]"
          >
            {error}
          </div>
        )}
        <div>
          <label htmlFor="reg-name" className="mb-1.5 block text-xs font-semibold text-[var(--ink)]">
            Full name
          </label>
          <Input
            id="reg-name"
            type="text"
            autoComplete="name"
            required
            placeholder="Aarav Sharma"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="reg-email" className="mb-1.5 block text-xs font-semibold text-[var(--ink)]">
            Email address
          </label>
          <Input
            id="reg-email"
            type="email"
            autoComplete="email"
            required
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="reg-pw" className="mb-1.5 block text-xs font-semibold text-[var(--ink)]">
            Password
          </label>
          <div className="relative">
            <Input
              id="reg-pw"
              type={showPw ? 'text' : 'password'}
              autoComplete="new-password"
              required
              placeholder="Min 8 chars, letters + numbers"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="pr-10"
            />
            <button
              type="button"
              onClick={() => setShowPw((v) => !v)}
              aria-label={showPw ? 'Hide password' : 'Show password'}
              className="absolute inset-y-0 right-2 flex items-center px-1.5 text-[var(--ink-muted)] hover:text-[var(--ink)]"
            >
              {showPw ? <EyeOffIcon className="h-4 w-4" /> : <EyeIcon className="h-4 w-4" />}
            </button>
          </div>
        </div>
        <div>
          <label htmlFor="reg-cpw" className="mb-1.5 block text-xs font-semibold text-[var(--ink)]">
            Confirm password
          </label>
          <Input
            id="reg-cpw"
            type={showPw ? 'text' : 'password'}
            autoComplete="new-password"
            required
            placeholder="Re-enter your password"
            value={confirmPw}
            onChange={(e) => setConfirmPw(e.target.value)}
          />
        </div>
        <Button type="submit" size="lg" className="w-full" disabled={submitting}>
          {submitting ? 'Creating account...' : 'Create account'}
        </Button>
      </form>
    </AuthShell>
  );
}
