import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { HeartPulse, Lock, Mail, ArrowRight, ShieldCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { getErrorMessage } from '../services/api';
import { Button, Card } from '../components/common/UI';

export default function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!email.trim() || !password) {
      setError('Please enter both your email and password.');
      return;
    }

    setSubmitting(true);
    try {
      const loggedInUser = await login(email.trim(), password);
      showToast('Welcome back to MindCare AI.', 'success');
      navigate(loggedInUser?.role === 'therapist' ? '/therapist/dashboard' : '/dashboard');
    } catch (err) {
      setError(getErrorMessage(err, 'Unable to sign in. Please check your credentials.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#F5F3FC] via-[#FAF9F6] to-[#F0F5F2] flex flex-col justify-center items-center p-4 sm:p-6">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2">
          <div className="inline-flex h-13 w-13 rounded-2xl bg-gradient-to-br from-[#65558F] to-[#597E6B] text-white items-center justify-center shadow-md">
            <HeartPulse className="h-7 w-7" />
          </div>
          <h1 className="text-2xl font-bold text-[#222629]">Welcome back to MindCare AI</h1>
          <p className="text-sm text-[#5A626A]">
            A calm, private space for emotional support and guided self-reflection.
          </p>
        </div>

        <Card className="p-6 sm:p-8">
          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-800">
                {error}
              </div>
            )}

            <div>
              <label htmlFor="email" className="block text-sm font-medium text-[#222629] mb-1.5">
                Email address
              </label>
              <div className="relative">
                <Mail className="h-4 w-4 text-[#5A626A] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
                />
              </div>
            </div>

            <div>
              <label htmlFor="password" className="block text-sm font-medium text-[#222629] mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="h-4 w-4 text-[#5A626A] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
                />
              </div>
            </div>

            <Button type="submit" disabled={submitting} className="w-full" size="lg">
              <span>{submitting ? 'Signing in...' : 'Sign In'}</span>
              <ArrowRight className="h-4 w-4" />
            </Button>
          </form>

          <p className="mt-5 text-center text-sm text-[#5A626A]">
            New to MindCare AI?{' '}
            <Link to="/register" className="font-semibold text-[#65558F] hover:underline">
              Create an account
            </Link>
          </p>
        </Card>

        <div className="flex items-start gap-2.5 text-xs text-[#5A626A] bg-white/80 border border-[#E5E1D8] rounded-xl p-3.5">
          <ShieldCheck className="h-4 w-4 text-[#446554] shrink-0 mt-0.5" />
          <p>
            MindCare AI provides mental well-being support and preliminary screenings. It is not a
            medical diagnosis tool or emergency service. In India, call Tele-MANAS at{' '}
            <strong>14416</strong> or emergency services at <strong>112</strong> if in immediate
            crisis.
          </p>
        </div>
      </div>
    </div>
  );
}
