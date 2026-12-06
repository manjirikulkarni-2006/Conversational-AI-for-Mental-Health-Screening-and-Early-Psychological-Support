import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  ChevronDown,
  ChevronUp,
  HeartPulse,
  Lock,
  Mail,
  PhoneCall,
  Stethoscope,
  User,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { getErrorMessage } from '../services/api';
import { Button, Card } from '../components/common/UI';

const RELATIONSHIPS = ['Parent', 'Spouse / Partner', 'Sibling', 'Guardian', 'Friend', 'Relative', 'Other'];
const COUNTRY_CODES = ['+91', '+1', '+44', '+61', '+971'];

export default function Register() {
  const [form, setForm] = useState({
    role: 'user',
    full_name: '',
    email: '',
    password: '',
    confirm_password: '',
    privacy_consent: false,
    memory_enabled: false,
  });

  // Optional Emergency Contact during profile setup (user role)
  const [addEmergencyContact, setAddEmergencyContact] = useState(false);
  const [ecForm, setEcForm] = useState({
    full_name: '',
    relationship: 'Parent',
    country_code: '+91',
    mobile_number: '',
    alt_country_code: '+91',
    alt_mobile_number: '',
    authorization_confirmed: false,
  });

  // Therapist professional setup (therapist role)
  const [therapistForm, setTherapistForm] = useState({
    qualifications: '',
    specializations_text: '',
    professional_description: '',
    license_number: '',
    availability: '',
    professional_phone_country_code: '+91',
    professional_phone_number: '',
    share_contact_number: false,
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

    const payload = {
      role: form.role,
      full_name: form.full_name.trim(),
      email: form.email.trim(),
      password: form.password,
      confirm_password: form.confirm_password,
      privacy_consent: form.privacy_consent,
      memory_enabled: form.role === 'user' ? form.memory_enabled : false,
    };

    if (form.role === 'user' && addEmergencyContact) {
      const digits = ecForm.mobile_number.replace(/[\s\-()]+/g, '');
      if (ecForm.full_name.trim().length < 2) {
        setError('Emergency contact full name must be at least 2 characters.');
        return;
      }
      if (!/^\d{7,15}$/.test(digits)) {
        setError('Emergency contact mobile number must contain 7 to 15 digits.');
        return;
      }
      if (ecForm.alt_mobile_number.trim()) {
        const altDigits = ecForm.alt_mobile_number.replace(/[\s\-()]+/g, '');
        if (!/^\d{7,15}$/.test(altDigits)) {
          setError('Alternative emergency contact number must contain 7 to 15 digits.');
          return;
        }
      }
      if (!ecForm.authorization_confirmed) {
        setError('Please confirm authorization for the emergency contact details.');
        return;
      }
      payload.emergency_contact = {
        full_name: ecForm.full_name.trim(),
        relationship: ecForm.relationship,
        country_code: ecForm.country_code,
        mobile_number: digits,
        alt_country_code: ecForm.alt_mobile_number.trim() ? ecForm.alt_country_code : null,
        alt_mobile_number: ecForm.alt_mobile_number.trim()
          ? ecForm.alt_mobile_number.replace(/[\s\-()]+/g, '')
          : null,
        authorization_confirmed: ecForm.authorization_confirmed,
        is_primary: true,
      };
    }

    if (form.role === 'therapist') {
      if (therapistForm.qualifications.trim().length < 2) {
        setError('Please provide your professional qualifications.');
        return;
      }
      if (therapistForm.professional_description.trim().length < 10) {
        setError('Please provide a short professional description (at least 10 characters).');
        return;
      }
      const phoneDigits = therapistForm.professional_phone_number.replace(/[\s\-()]+/g, '');
      if (therapistForm.share_contact_number && !/^\d{7,15}$/.test(phoneDigits)) {
        setError('Please enter a valid professional phone number to share it with patients.');
        return;
      }
      payload.therapist_profile = {
        qualifications: therapistForm.qualifications.trim(),
        specializations: therapistForm.specializations_text
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        professional_description: therapistForm.professional_description.trim(),
        license_number: therapistForm.license_number.trim() || null,
        availability: therapistForm.availability.trim() || null,
        professional_phone_country_code: phoneDigits
          ? therapistForm.professional_phone_country_code
          : null,
        professional_phone_number: phoneDigits || null,
        share_contact_number: therapistForm.share_contact_number,
      };
    }

    setSubmitting(true);
    try {
      const user = await register(payload);
      showToast('Account created! Welcome to MindCare AI.', 'success');
      navigate(user?.role === 'therapist' ? '/therapist/dashboard' : '/dashboard');
    } catch (err) {
      setError(getErrorMessage(err, 'Registration failed. Please review your details.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#F5F3FC] via-[#FAF9F6] to-[#F0F5F2] flex flex-col justify-center items-center p-4 sm:p-6">
      <div className="w-full max-w-xl space-y-6">
        <div className="text-center space-y-2">
          <div className="inline-flex h-13 w-13 rounded-2xl bg-gradient-to-br from-[#65558F] to-[#597E6B] text-white items-center justify-center shadow-md">
            <HeartPulse className="h-7 w-7" />
          </div>
          <h1 className="text-2xl font-bold text-[#222629]">Create your MindCare AI account</h1>
          <p className="text-sm text-[#5A626A]">
            Private, consent-first mental well-being tracking and supportive care connections.
          </p>
        </div>

        <Card className="p-6 sm:p-8">
          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-800">
                {error}
              </div>
            )}

            {/* Account Role Selection */}
            <div>
              <span className="block text-sm font-medium text-[#222629] mb-1.5">Account Type</span>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => setForm((p) => ({ ...p, role: 'user' }))}
                  className={`flex items-center gap-2.5 p-3 rounded-xl border text-left cursor-pointer transition-colors ${
                    form.role === 'user'
                      ? 'bg-[#F5F3FC] border-[#65558F] text-[#222629] ring-2 ring-[#65558F]/20'
                      : 'bg-[#FAF9F6] border-[#E5E1D8] text-[#5A626A]'
                  }`}
                >
                  <User className="h-4.5 w-4.5 text-[#65558F] shrink-0" />
                  <div>
                    <p className="text-xs font-semibold text-[#222629]">Personal User</p>
                    <p className="text-[11px] text-[#5A626A]">AI support, screenings &amp; therapist care</p>
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => setForm((p) => ({ ...p, role: 'therapist' }))}
                  className={`flex items-center gap-2.5 p-3 rounded-xl border text-left cursor-pointer transition-colors ${
                    form.role === 'therapist'
                      ? 'bg-[#F0F5F2] border-[#446554] text-[#222629] ring-2 ring-[#446554]/20'
                      : 'bg-[#FAF9F6] border-[#E5E1D8] text-[#5A626A]'
                  }`}
                >
                  <Stethoscope className="h-4.5 w-4.5 text-[#446554] shrink-0" />
                  <div>
                    <p className="text-xs font-semibold text-[#222629]">Therapist Account</p>
                    <p className="text-[11px] text-[#5A626A]">Connect with &amp; message patients</p>
                  </div>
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
                  placeholder={form.role === 'therapist' ? 'Dr. / Counselor Full Name' : 'Your full name'}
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

            {/* Optional Emergency Contact during Profile Setup (Users only) */}
            {form.role === 'user' && (
              <div className="rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] p-3.5 space-y-3">
                <button
                  type="button"
                  onClick={() => setAddEmergencyContact((v) => !v)}
                  className="w-full flex items-center justify-between text-left cursor-pointer"
                >
                  <div className="flex items-center gap-2">
                    <PhoneCall className="h-4 w-4 text-[#446554]" />
                    <div>
                      <p className="text-xs font-semibold text-[#222629]">
                        Profile Setup: Emergency / Guardian Contact (Optional)
                      </p>
                      <p className="text-[11px] text-[#5A626A]">
                        Private to you only. Never shared with therapists or accessed by AI.
                      </p>
                    </div>
                  </div>
                  {addEmergencyContact ? (
                    <ChevronUp className="h-4 w-4 text-[#5A626A]" />
                  ) : (
                    <ChevronDown className="h-4 w-4 text-[#5A626A]" />
                  )}
                </button>

                {addEmergencyContact && (
                  <div className="space-y-3 pt-2 border-t border-[#E5E1D8]">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <input
                        type="text"
                        value={ecForm.full_name}
                        onChange={(e) => setEcForm((p) => ({ ...p, full_name: e.target.value }))}
                        placeholder="Contact full name *"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                      />
                      <select
                        value={ecForm.relationship}
                        onChange={(e) =>
                          setEcForm((p) => ({ ...p, relationship: e.target.value }))
                        }
                        className="w-full rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                      >
                        {RELATIONSHIPS.map((r) => (
                          <option key={r} value={r}>
                            {r}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="grid grid-cols-3 gap-2">
                      <select
                        value={ecForm.country_code}
                        onChange={(e) =>
                          setEcForm((p) => ({ ...p, country_code: e.target.value }))
                        }
                        className="rounded-xl border border-[#E5E1D8] bg-white px-2.5 py-2 text-xs"
                      >
                        {COUNTRY_CODES.map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                      </select>
                      <input
                        type="tel"
                        value={ecForm.mobile_number}
                        onChange={(e) =>
                          setEcForm((p) => ({ ...p, mobile_number: e.target.value }))
                        }
                        placeholder="Mobile number *"
                        className="col-span-2 rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                      />
                    </div>

                    <div className="grid grid-cols-3 gap-2">
                      <select
                        value={ecForm.alt_country_code}
                        onChange={(e) =>
                          setEcForm((p) => ({ ...p, alt_country_code: e.target.value }))
                        }
                        className="rounded-xl border border-[#E5E1D8] bg-white px-2.5 py-2 text-xs"
                      >
                        {COUNTRY_CODES.map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                      </select>
                      <input
                        type="tel"
                        value={ecForm.alt_mobile_number}
                        onChange={(e) =>
                          setEcForm((p) => ({ ...p, alt_mobile_number: e.target.value }))
                        }
                        placeholder="Alternative number (optional)"
                        className="col-span-2 rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                      />
                    </div>

                    <label className="flex items-start gap-2 text-[11px] text-[#222629] cursor-pointer">
                      <input
                        type="checkbox"
                        checked={ecForm.authorization_confirmed}
                        onChange={(e) =>
                          setEcForm((p) => ({ ...p, authorization_confirmed: e.target.checked }))
                        }
                        className="mt-0.5 rounded border-[#D7CCE9] text-[#65558F]"
                      />
                      <span>
                        I confirm I am authorized to provide this person&apos;s contact details.
                        MindCare AI never auto-calls or auto-notifies contacts.
                      </span>
                    </label>
                  </div>
                )}
              </div>
            )}

            {/* Therapist Profile Setup */}
            {form.role === 'therapist' && (
              <div className="rounded-xl border border-[#C3D8CB] bg-[#F0F5F2]/60 p-4 space-y-3">
                <p className="text-xs font-semibold text-[#375345]">
                  Therapist Professional Setup (Verification starts as Pending)
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <input
                    type="text"
                    required
                    value={therapistForm.qualifications}
                    onChange={(e) =>
                      setTherapistForm((p) => ({ ...p, qualifications: e.target.value }))
                    }
                    placeholder="Qualifications (e.g., M.Phil Clinical Psychology) *"
                    className="w-full rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                  />
                  <input
                    type="text"
                    value={therapistForm.specializations_text}
                    onChange={(e) =>
                      setTherapistForm((p) => ({ ...p, specializations_text: e.target.value }))
                    }
                    placeholder="Specializations (comma-separated, e.g. CBT, Anxiety)"
                    className="w-full rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                  />
                </div>
                <textarea
                  rows={2}
                  required
                  value={therapistForm.professional_description}
                  onChange={(e) =>
                    setTherapistForm((p) => ({ ...p, professional_description: e.target.value }))
                  }
                  placeholder="Short professional description and therapeutic approach *"
                  className="w-full rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                />
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <input
                    type="text"
                    value={therapistForm.license_number}
                    onChange={(e) =>
                      setTherapistForm((p) => ({ ...p, license_number: e.target.value }))
                    }
                    placeholder="License / Registration No. (optional)"
                    className="w-full rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                  />
                  <input
                    type="text"
                    value={therapistForm.availability}
                    onChange={(e) =>
                      setTherapistForm((p) => ({ ...p, availability: e.target.value }))
                    }
                    placeholder="Availability (e.g., Mon–Fri 10am–5pm IST)"
                    className="w-full rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                  />
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <select
                    value={therapistForm.professional_phone_country_code}
                    onChange={(e) =>
                      setTherapistForm((p) => ({
                        ...p,
                        professional_phone_country_code: e.target.value,
                      }))
                    }
                    className="rounded-xl border border-[#E5E1D8] bg-white px-2.5 py-2 text-xs"
                  >
                    {COUNTRY_CODES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                  <input
                    type="tel"
                    value={therapistForm.professional_phone_number}
                    onChange={(e) =>
                      setTherapistForm((p) => ({
                        ...p,
                        professional_phone_number: e.target.value,
                      }))
                    }
                    placeholder="Professional phone (optional)"
                    className="col-span-2 rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                  />
                </div>
                <label className="flex items-center gap-2 text-[11px] text-[#222629] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={therapistForm.share_contact_number}
                    onChange={(e) =>
                      setTherapistForm((p) => ({ ...p, share_contact_number: e.target.checked }))
                    }
                    className="rounded border-[#C3D8CB] text-[#446554]"
                  />
                  <span>Share professional contact number with patients (kept private if unchecked)</span>
                </label>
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
                  non-diagnostic mental well-being platform and consent to secure data storage for
                  my account.
                </span>
              </label>

              {form.role === 'user' && (
                <label className="flex items-start gap-2.5 text-xs text-[#5A626A] cursor-pointer p-3 rounded-xl bg-[#F5F3FC]/60 border border-[#D7CCE9]">
                  <input
                    type="checkbox"
                    checked={form.memory_enabled}
                    onChange={handleChange('memory_enabled')}
                    className="mt-0.5 rounded border-[#D7CCE9] text-[#65558F] focus:ring-[#7B6BA8]"
                  />
                  <span>
                    <strong>Optional Conversation Memory:</strong> Allow MindCare AI to save brief
                    summaries of my AI conversations so follow-ups stay personalized. You can toggle
                    or delete memories anytime in Profile Settings.
                  </span>
                </label>
              )}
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
