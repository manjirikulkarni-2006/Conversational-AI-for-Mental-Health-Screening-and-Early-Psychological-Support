import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { HeartPulse, Lock, Mail, User, ArrowRight, Stethoscope } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { getErrorMessage } from '../services/api';
import { Button, Card } from '../components/common/UI';

export default function Register() {
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    confirm_password: '',
    role: 'user',
    qualifications: '',
    specializations: '',
    license_number: '',
    issuing_authority: '',
    privacy_consent: false,
    memory_enabled: false,
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const { register } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const handleChange = (field) => (e) => {
    const val = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    setForm((prev) => ({ ...prev, [field]: val }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (form.full_name.trim().length < 2) {
      setError('Full name must be at least 2 characters.');
      return;
    }
    if (form.password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    if (form.password !== form.confirm_password) {
      setError('Password and confirmation do not match.');
      return;
    }
    if (!form.privacy_consent) {
      setError('Please review and accept the privacy consent to register.');
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        password: form.password,
        confirm_password: form.confirm_password,
        role: form.role,
        privacy_consent: form.privacy_consent,
        memory_enabled: form.role === 'user' ? form.memory_enabled : false,
      };
      if (form.role === 'therapist') {
        payload.qualifications = form.qualifications.trim() || undefined;
        payload.license_number = form.license_number.trim() || undefined;
        payload.issuing_authority = form.issuing_authority.trim() || undefined;
        payload.specializations = form.specializations
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean);
      }
      const createdUser = await register(payload);
      showToast('Account created! Welcome to MindCare AI.', 'success');
      navigate(createdUser?.role === 'therapist' ? '/therapist-dashboard' : '/dashboard');
    } catch (err) {
      setError(getErrorMessage(err, 'Registration failed. Please review your details.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#F5F3FC] via-[#FAF9F6] to-[#F0F5F2] flex flex-col justify-center items-center p-4 sm:p-6">
      <div className="w-full max-w-lg space-y-6">
        <div className="text-center space-y-2">
          <div className="inline-flex h-13 w-13 rounded-2xl bg-gradient-to-br from-[#65558F] to-[#597E6B] text-white items-center justify-center shadow-md">
            <HeartPulse className="h-7 w-7" />
          </div>
          <h1 className="text-2xl font-bold text-[#222629]">Create your MindCare AI account</h1>
          <p className="text-sm text-[#5A626A]">
            Private, consent-first mental well-being tracking and supportive conversations.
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
              <label className="block text-sm font-medium text-[#222629] mb-1.5">
                Account Type
              </label>
              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => setForm((p) => ({ ...p, role: 'user' }))}
                  className={`flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl border text-xs sm:text-sm font-medium cursor-pointer transition-colors ${
                    form.role === 'user'
                      ? 'bg-[#F5F3FC] border-[#65558F] text-[#4C3E73]'
                      : 'bg-[#FAF9F6] border-[#E5E1D8] text-[#5A626A]'
                  }`}
                >
                  <User className="h-4 w-4" />
                  <span>Seeking Support</span>
                </button>
                <button
                  type="button"
                  onClick={() => setForm((p) => ({ ...p, role: 'therapist' }))}
                  className={`flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl border text-xs sm:text-sm font-medium cursor-pointer transition-colors ${
                    form.role === 'therapist'
                      ? 'bg-[#F0F5F2] border-[#446554] text-[#375345]'
                      : 'bg-[#FAF9F6] border-[#E5E1D8] text-[#5A626A]'
                  }`}
                >
                  <Stethoscope className="h-4 w-4" />
                  <span>Therapist</span>
                </button>
              </div>
            </div>

            <div>
              <label htmlFor="full_name" className="block text-sm font-medium text-[#222629] mb-1.5">
                Full name
              </label>
              <div className="relative">
                <User className="h-4 w-4 text-[#5A626A] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="full_name"
                  type="text"
                  required
                  value={form.full_name}
                  onChange={handleChange('full_name')}
                  placeholder="Your full name"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
                />
              </div>
            </div>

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
                  value={form.email}
                  onChange={handleChange('email')}
                  placeholder="you@example.com"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="password" className="block text-sm font-medium text-[#222629] mb-1.5">
                  Password (min 8 chars)
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-[#5A626A] absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    id="password"
                    type="password"
                    required
                    minLength={8}
                    value={form.password}
                    onChange={handleChange('password')}
                    placeholder="Create password"
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="confirm_password"
                  className="block text-sm font-medium text-[#222629] mb-1.5"
                >
                  Confirm password
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-[#5A626A] absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    id="confirm_password"
                    type="password"
                    required
                    minLength={8}
                    value={form.confirm_password}
                    onChange={handleChange('confirm_password')}
                    placeholder="Repeat password"
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
                  />
                </div>
              </div>
            </div>

            {form.role === 'therapist' && (
              <div className="p-4 rounded-xl bg-[#F0F5F2]/60 border border-[#C3D8CB] space-y-3">
                <p className="text-xs font-semibold text-[#375345]">
                  Therapist Credentials (can also be completed in Professional Profile)
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <input
                    type="text"
                    value={form.qualifications}
                    onChange={handleChange('qualifications')}
                    placeholder="Qualifications (e.g., M.A. Clinical Psychology)"
                    className="w-full px-3 py-2 rounded-xl border border-[#E5E1D8] bg-white text-xs sm:text-sm"
                  />
                  <input
                    type="text"
                    value={form.specializations}
                    onChange={handleChange('specializations')}
                    placeholder="Specializations (comma-separated)"
                    className="w-full px-3 py-2 rounded-xl border border-[#E5E1D8] bg-white text-xs sm:text-sm"
                  />
                  <input
                    type="text"
                    value={form.license_number}
                    onChange={handleChange('license_number')}
                    placeholder="License / Registration No. (optional)"
                    className="w-full px-3 py-2 rounded-xl border border-[#E5E1D8] bg-white text-xs sm:text-sm"
                  />
                  <input
                    type="text"
                    value={form.issuing_authority}
                    onChange={handleChange('issuing_authority')}
                    placeholder="Issuing Council / Authority (optional)"
                    className="w-full px-3 py-2 rounded-xl border border-[#E5E1D8] bg-white text-xs sm:text-sm"
                  />
                </div>
              </div>
            )}

            <div className="space-y-3 pt-1">
              <label className="flex items-start gap-2.5 text-xs text-[#222629] cursor-pointer p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
                <input
                  type="checkbox"
                  checked={form.privacy_consent}
                  onChange={handleChange('privacy_consent')}
                  className="mt-0.5 rounded border-[#D7CCE9] text-[#65558F] focus:ring-[#7B6BA8]"
                />
                <span>
                  <strong>Privacy Consent (Required):</strong> I understand MindCare AI is a
                  non-diagnostic mental well-being companion and consent to storing my mood logs,
                  assessments, and chat records securely for my personal use.
                </span>
              </label>

              <label className="flex items-start gap-2.5 text-xs text-[#5A626A] cursor-pointer p-3 rounded-xl bg-[#F5F3FC]/60 border border-[#D7CCE9]">
                <input
                  type="checkbox"
                  checked={form.memory_enabled}
                  onChange={handleChange('memory_enabled')}
                  className="mt-0.5 rounded border-[#D7CCE9] text-[#65558F] focus:ring-[#7B6BA8]"
                />
                <span>
                  <strong>Optional Conversation Memory:</strong> Allow MindCare AI to save brief
                  summaries of my conversations so follow-ups stay personalized. You can toggle or
                  delete memories anytime in Profile Settings.
                </span>
              </label>
            </div>

            <Button type="submit" disabled={submitting} className="w-full" size="lg">
              <span>{submitting ? 'Creating account...' : 'Create Account'}</span>
              <ArrowRight className="h-4 w-4" />
            </Button>
          </form>

          <p className="mt-5 text-center text-sm text-[#5A626A]">
            Already have an account?{' '}
            <Link to="/login" className="font-semibold text-[#65558F] hover:underline">
              Sign in
            </Link>
          </p>
        </Card>
      </div>
    </div>
  );
}
