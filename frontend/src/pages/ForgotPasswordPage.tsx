import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Mail,
  RefreshCw,
  ShieldCheck,
  Timer,
} from 'lucide-react';
import { BrandLogo } from '../components/BrandLogo';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';

type Step = 'email' | 'otp' | 'reset' | 'success';

interface RuleCheck {
  label: string;
  ok: boolean;
}

function formatTimer(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(s / 60);
  const secs = s % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export const ForgotPasswordPage: React.FC = () => {
  const { toast } = useToast();

  const [step, setStep] = useState<Step>('email');
  const [email, setEmail] = useState('');
  const [digits, setDigits] = useState<string[]>(['', '', '', '', '', '']);
  const [resetToken, setResetToken] = useState('');

  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showNew, setShowNew] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);

  const [otpSecondsLeft, setOtpSecondsLeft] = useState(0);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');

  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);

  useEffect(() => {
    if (step !== 'otp') return;
    if (otpSecondsLeft <= 0 && resendCooldown <= 0) return;
    const t = window.setInterval(() => {
      setOtpSecondsLeft((s) => (s > 0 ? s - 1 : 0));
      setResendCooldown((c) => (c > 0 ? c - 1 : 0));
    }, 1000);
    return () => window.clearInterval(t);
  }, [step, otpSecondsLeft, resendCooldown]);

  const rules: RuleCheck[] = useMemo(
    () => [
      { label: 'At least 8 characters', ok: newPassword.length >= 8 },
      { label: 'One uppercase letter (A–Z)', ok: /[A-Z]/.test(newPassword) },
      { label: 'One lowercase letter (a–z)', ok: /[a-z]/.test(newPassword) },
      { label: 'One number (0–9)', ok: /\d/.test(newPassword) },
      { label: 'One special character (!@#$...)', ok: /[^A-Za-z0-9]/.test(newPassword) },
    ],
    [newPassword]
  );

  const passedCount = rules.filter((r) => r.ok).length;
  const passwordsMatch = newPassword.length > 0 && confirmPassword === newPassword;
  const canSubmitReset = passedCount === rules.length && passwordsMatch && !busy;

  const strengthMeta = useMemo(() => {
    if (passedCount <= 1) return { label: 'Very Weak', width: '20%', color: 'bg-red-500', text: 'text-red-600' };
    if (passedCount === 2) return { label: 'Weak', width: '40%', color: 'bg-orange-500', text: 'text-orange-600' };
    if (passedCount === 3) return { label: 'Fair', width: '60%', color: 'bg-amber-500', text: 'text-amber-600' };
    if (passedCount === 4) return { label: 'Good', width: '80%', color: 'bg-emerald-500', text: 'text-emerald-600' };
    return { label: 'Strong', width: '100%', color: 'bg-fresh-green', text: 'text-fresh-green' };
  }, [passedCount]);

  const otpValue = digits.join('');

  const handleRequestOtp = async (e?: React.FormEvent, isResend = false) => {
    e?.preventDefault();
    setError('');
    setInfo('');
    const trimmed = email.trim();
    if (!trimmed) {
      setError('Please enter your registered email address.');
      return;
    }

    setBusy(true);
    try {
      const res = await api.forgotPassword(trimmed);
      setOtpSecondsLeft(res.expires_in_seconds || 300);
      setResendCooldown(res.resend_cooldown_seconds || 60);
      setDigits(['', '', '', '', '', '']);
      setInfo(res.message);
      setStep('otp');
      toast(isResend ? 'A new verification code has been requested.' : 'Verification code request processed.', 'success');
      window.setTimeout(() => inputRefs.current[0]?.focus(), 60);
    } catch (err: any) {
      const msg = err?.message || 'Unable to send verification code. Please try again.';
      setError(msg);
      toast(msg, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleDigitChange = (idx: number, val: string) => {
    const clean = val.replace(/\D/g, '');
    if (!clean) {
      setDigits((prev) => {
        const next = [...prev];
        next[idx] = '';
        return next;
      });
      return;
    }
    if (clean.length > 1) {
      const next = [...digits];
      clean.slice(0, 6 - idx).split('').forEach((ch, offset) => {
        next[idx + offset] = ch;
      });
      setDigits(next);
      const focusIdx = Math.min(5, idx + clean.length);
      inputRefs.current[focusIdx]?.focus();
      return;
    }
    setDigits((prev) => {
      const next = [...prev];
      next[idx] = clean;
      return next;
    });
    if (idx < 5) inputRefs.current[idx + 1]?.focus();
  };

  const handleDigitKeyDown = (idx: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace' && !digits[idx] && idx > 0) {
      inputRefs.current[idx - 1]?.focus();
    } else if (e.key === 'ArrowLeft' && idx > 0) {
      inputRefs.current[idx - 1]?.focus();
    } else if (e.key === 'ArrowRight' && idx < 5) {
      inputRefs.current[idx + 1]?.focus();
    }
  };

  const handleOtpPaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    e.preventDefault();
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!pasted) return;
    const next = ['', '', '', '', '', ''];
    pasted.split('').forEach((ch, i) => {
      next[i] = ch;
    });
    setDigits(next);
    inputRefs.current[Math.min(5, pasted.length - 1)]?.focus();
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setInfo('');
    if (!/^\d{6}$/.test(otpValue)) {
      setError('Please enter the complete 6-digit verification code.');
      return;
    }
    if (otpSecondsLeft <= 0) {
      setError('This verification code has expired. Please resend a new code.');
      return;
    }

    setBusy(true);
    try {
      const res = await api.verifyResetOtp(email.trim(), otpValue);
      setResetToken(res.reset_token);
      setInfo(res.message);
      setStep('reset');
      toast('Email verified! Set your new password.', 'success');
    } catch (err: any) {
      const msg = err?.message || 'Invalid verification code.';
      setError(msg);
      toast(msg, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleResetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setInfo('');
    if (!canSubmitReset) return;

    setBusy(true);
    try {
      const res = await api.resetPassword({
        reset_token: resetToken,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      setInfo(res.message);
      setResetToken('');
      setNewPassword('');
      setConfirmPassword('');
      setStep('success');
      toast('Password updated successfully!', 'success');
    } catch (err: any) {
      const msg = err?.message || 'Could not reset password. Please try again.';
      setError(msg);
      toast(msg, 'error');
    } finally {
      setBusy(false);
    }
  };

  const resetToEmailStep = () => {
    setError('');
    setInfo('');
    setDigits(['', '', '', '', '', '']);
    setResetToken('');
    setStep('email');
  };

  return (
    <div className="min-h-[calc(100vh-72px)] flex items-center justify-center p-4 py-10">
      <div className="w-full max-w-md bg-white dark:bg-[#16201B] rounded-3xl p-8 shadow-floating border border-forest/10 space-y-6">
        <div className="text-center space-y-2">
          <div className="inline-block">
            <BrandLogo />
          </div>
          {step === 'email' && (
            <>
              <h1 className="font-display font-extrabold text-2xl">Forgot Password?</h1>
              <p className="text-xs opacity-70 leading-relaxed">
                Enter your registered email address to receive a verification code.
              </p>
            </>
          )}
          {step === 'otp' && (
            <>
              <h1 className="font-display font-extrabold text-2xl">Verify Your Email</h1>
              <p className="text-xs opacity-70 leading-relaxed">
                Enter the 6-digit code sent to{' '}
                <span className="font-bold text-charcoal dark:text-white">{email.trim()}</span>.
              </p>
            </>
          )}
          {step === 'reset' && (
            <>
              <h1 className="font-display font-extrabold text-2xl">Reset Password</h1>
              <p className="text-xs opacity-70 leading-relaxed">
                Choose a strong new password for your Twiggy Genie account.
              </p>
            </>
          )}
          {step === 'success' && (
            <>
              <div className="mx-auto w-14 h-14 rounded-full bg-emerald-50 dark:bg-emerald-950/60 flex items-center justify-center mt-2">
                <CheckCircle2 className="w-8 h-8 text-fresh-green" />
              </div>
              <h1 className="font-display font-extrabold text-2xl">Password Reset Successful!</h1>
              <p className="text-sm opacity-75 leading-relaxed">
                Your password has been updated successfully. You can now sign in using your new password.
              </p>
            </>
          )}
        </div>

        {/* Step progress dots */}
        {step !== 'success' && (
          <div className="flex items-center justify-center gap-2" aria-label="Password reset progress">
            {(['email', 'otp', 'reset'] as Step[]).map((s, idx) => {
              const order = ['email', 'otp', 'reset'].indexOf(step);
              const active = idx === order;
              const done = idx < order;
              return (
                <div
                  key={s}
                  className={`h-1.5 rounded-full transition-all duration-300 ${
                    active ? 'w-8 bg-dark-green dark:bg-emerald-400' : done ? 'w-4 bg-fresh-green' : 'w-4 bg-forest/15 dark:bg-white/15'
                  }`}
                />
              );
            })}
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-2xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800/50 px-4 py-3 text-xs text-red-800 dark:text-red-200 leading-relaxed"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {info && !error && step !== 'success' && (
          <div className="flex items-start gap-2.5 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/40 px-4 py-3 text-xs text-forest dark:text-emerald-200 leading-relaxed">
            <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{info}</span>
          </div>
        )}

        {/* Step 1: Enter Email */}
        {step === 'email' && (
          <form onSubmit={(e) => handleRequestOtp(e, false)} className="space-y-4">
            <div>
              <label htmlFor="reset-email" className="text-xs font-bold block mb-1.5">
                Email Address
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 opacity-45" />
                <input
                  id="reset-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 pl-10 pr-4 py-2.5 text-sm outline-none focus:border-forest dark:focus:border-emerald-400 transition-colors"
                  placeholder="you@example.com"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={busy}
              className="w-full py-3 rounded-full bg-dark-green hover:bg-forest text-white font-bold text-sm transition-colors disabled:opacity-50"
            >
              {busy ? 'Sending OTP...' : 'Send OTP'}
            </button>

            <div className="text-center pt-1">
              <Link
                to="/login"
                className="inline-flex items-center gap-1.5 text-xs font-bold text-forest dark:text-emerald-300 hover:underline"
              >
                <ArrowLeft className="w-3.5 h-3.5" /> Back to Sign In
              </Link>
            </div>
          </form>
        )}

        {/* Step 2: Verify 6-digit OTP */}
        {step === 'otp' && (
          <form onSubmit={handleVerifyOtp} className="space-y-5">
            <div className="flex items-center justify-between gap-2" role="group" aria-label="6-digit OTP code">
              {digits.map((digit, idx) => (
                <input
                  key={idx}
                  ref={(el) => {
                    inputRefs.current[idx] = el;
                  }}
                  type="text"
                  inputMode="numeric"
                  autoComplete={idx === 0 ? 'one-time-code' : 'off'}
                  maxLength={6}
                  value={digit}
                  onChange={(e) => handleDigitChange(idx, e.target.value)}
                  onKeyDown={(e) => handleDigitKeyDown(idx, e)}
                  onPaste={handleOtpPaste}
                  aria-label={`Digit ${idx + 1}`}
                  className="w-11 h-12 sm:w-12 sm:h-13 rounded-xl bg-cream dark:bg-[#0F1713] border-2 border-forest/15 focus:border-forest dark:focus:border-emerald-400 text-center text-lg font-extrabold outline-none transition-colors"
                />
              ))}
            </div>

            <div className="flex items-center justify-between text-xs px-1">
              <span
                className={`inline-flex items-center gap-1.5 font-semibold ${
                  otpSecondsLeft <= 30 ? 'text-red-600 dark:text-red-400' : 'text-charcoal/70 dark:text-white/70'
                }`}
              >
                <Timer className="w-3.5 h-3.5" />
                {otpSecondsLeft > 0 ? `Expires in ${formatTimer(otpSecondsLeft)}` : 'Code expired'}
              </span>

              <button
                type="button"
                disabled={busy || resendCooldown > 0}
                onClick={() => handleRequestOtp(undefined, true)}
                className="inline-flex items-center gap-1 font-bold text-forest dark:text-emerald-300 hover:underline disabled:opacity-45 disabled:no-underline"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                {resendCooldown > 0 ? `Resend in ${resendCooldown}s` : 'Resend OTP'}
              </button>
            </div>

            <button
              type="submit"
              disabled={busy || otpValue.length !== 6 || otpSecondsLeft <= 0}
              className="w-full py-3 rounded-full bg-dark-green hover:bg-forest text-white font-bold text-sm transition-colors disabled:opacity-50"
            >
              {busy ? 'Verifying...' : 'Verify OTP'}
            </button>

            <div className="flex items-center justify-between text-xs pt-1">
              <button
                type="button"
                onClick={resetToEmailStep}
                className="font-bold text-forest dark:text-emerald-300 hover:underline"
              >
                Change Email
              </button>
              <Link to="/login" className="opacity-70 hover:opacity-100 hover:underline">
                Back to Sign In
              </Link>
            </div>
          </form>
        )}

        {/* Step 3: Reset Password */}
        {step === 'reset' && (
          <form onSubmit={handleResetPassword} className="space-y-4">
            <div>
              <label htmlFor="new-password" className="text-xs font-bold block mb-1.5">
                New Password
              </label>
              <div className="relative">
                <KeyRound className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 opacity-45" />
                <input
                  id="new-password"
                  type={showNew ? 'text' : 'password'}
                  required
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 pl-10 pr-10 py-2.5 text-sm outline-none focus:border-forest dark:focus:border-emerald-400 transition-colors"
                  placeholder="Enter new password"
                />
                <button
                  type="button"
                  onClick={() => setShowNew((v) => !v)}
                  aria-label={showNew ? 'Hide new password' : 'Show new password'}
                  className="absolute right-3 top-1/2 -translate-y-1/2 opacity-55 hover:opacity-100"
                >
                  {showNew ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            {newPassword.length > 0 && (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-[11px] font-bold">
                  <span className="opacity-65">Password strength</span>
                  <span className={strengthMeta.text}>{strengthMeta.label}</span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-forest/10 dark:bg-white/10 overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-300 ${strengthMeta.color}`}
                    style={{ width: strengthMeta.width }}
                  />
                </div>
              </div>
            )}

            <div>
              <label htmlFor="confirm-password" className="text-xs font-bold block mb-1.5">
                Confirm New Password
              </label>
              <div className="relative">
                <KeyRound className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 opacity-45" />
                <input
                  id="confirm-password"
                  type={showConfirm ? 'text' : 'password'}
                  required
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 pl-10 pr-10 py-2.5 text-sm outline-none focus:border-forest dark:focus:border-emerald-400 transition-colors"
                  placeholder="Re-enter new password"
                />
                <button
                  type="button"
                  onClick={() => setShowConfirm((v) => !v)}
                  aria-label={showConfirm ? 'Hide confirmation password' : 'Show confirmation password'}
                  className="absolute right-3 top-1/2 -translate-y-1/2 opacity-55 hover:opacity-100"
                >
                  {showConfirm ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              {confirmPassword.length > 0 && !passwordsMatch && (
                <p className="text-[11px] font-semibold text-red-600 dark:text-red-400 mt-1">
                  Passwords do not match.
                </p>
              )}
            </div>

            <div className="rounded-2xl bg-cream/80 dark:bg-[#0F1713] border border-forest/10 p-3.5 space-y-1.5">
              <p className="text-[11px] font-bold uppercase tracking-wider opacity-60 mb-1">
                Password requirements
              </p>
              {rules.map((r) => (
                <div
                  key={r.label}
                  className={`flex items-center gap-2 text-xs font-medium ${
                    r.ok ? 'text-fresh-green' : 'text-charcoal/60 dark:text-white/55'
                  }`}
                >
                  <CheckCircle2 className={`w-3.5 h-3.5 shrink-0 ${r.ok ? 'opacity-100' : 'opacity-30'}`} />
                  <span>{r.label}</span>
                </div>
              ))}
            </div>

            <button
              type="submit"
              disabled={!canSubmitReset}
              className="w-full py-3 rounded-full bg-dark-green hover:bg-forest text-white font-bold text-sm transition-colors disabled:opacity-45 disabled:cursor-not-allowed"
            >
              {busy ? 'Updating Password...' : 'Reset Password'}
            </button>

            <div className="text-center pt-1">
              <button
                type="button"
                onClick={resetToEmailStep}
                className="text-xs font-semibold opacity-70 hover:opacity-100 hover:underline"
              >
                Start over
              </button>
            </div>
          </form>
        )}

        {/* Step 4: Success */}
        {step === 'success' && (
          <Link
            to="/login"
            className="block w-full text-center py-3 rounded-full bg-dark-green hover:bg-forest text-white font-bold text-sm transition-colors"
          >
            Back to Sign In
          </Link>
        )}
      </div>
    </div>
  );
};
