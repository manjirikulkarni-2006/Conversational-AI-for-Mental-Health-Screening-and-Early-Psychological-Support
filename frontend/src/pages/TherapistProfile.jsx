import React, { useEffect, useState } from 'react';
import { Clock, Save, ShieldCheck, Stethoscope } from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, LoadingSpinner } from '../components/common/UI';
import { therapistService } from '../services/therapistService';
import { getErrorMessage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const COUNTRY_CODES = ['+91', '+1', '+44', '+61', '+971'];

export default function TherapistProfile() {
  const [profile, setProfile] = useState(null);
  const [form, setForm] = useState({
    full_name: '',
    qualifications: '',
    specializations_text: '',
    professional_description: '',
    license_number: '',
    availability: '',
    professional_phone_country_code: '+91',
    professional_phone_number: '',
    share_contact_number: false,
    is_accepting_patients: true,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const { user, updateUser } = useAuth();
  const { showToast } = useToast();

  const loadProfile = async () => {
    setLoading(true);
    try {
      const data = await therapistService.getOwnProfile();
      setProfile(data);
      setForm({
        full_name: data.full_name || '',
        qualifications: data.qualifications || '',
        specializations_text: (data.specializations || []).join(', '),
        professional_description: data.professional_description || '',
        license_number: data.license_number || '',
        availability: data.availability || '',
        professional_phone_country_code: data.professional_phone_country_code || '+91',
        professional_phone_number: data.professional_phone_number || '',
        share_contact_number: Boolean(data.share_contact_number),
        is_accepting_patients: Boolean(data.is_accepting_patients),
      });
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load therapist profile.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProfile();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSaving(true);
    try {
      const payload = {
        full_name: form.full_name.trim(),
        qualifications: form.qualifications.trim(),
        specializations: form.specializations_text
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        professional_description: form.professional_description.trim(),
        license_number: form.license_number.trim() || null,
        availability: form.availability.trim() || null,
        professional_phone_country_code: form.professional_phone_number.trim()
          ? form.professional_phone_country_code
          : null,
        professional_phone_number: form.professional_phone_number.trim() || null,
        share_contact_number: form.share_contact_number,
        is_accepting_patients: form.is_accepting_patients,
      };
      const updated = await therapistService.updateOwnProfile(payload);
      setProfile(updated);
      if (user) {
        updateUser({ ...user, full_name: updated.full_name });
      }
      showToast('Professional profile updated.', 'success');
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to save professional profile.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell
      title="Professional Profile"
      description="Manage your therapist credentials, availability, and contact visibility."
    >
      {loading ? (
        <LoadingSpinner label="Loading professional profile..." />
      ) : (
        <div className="max-w-3xl mx-auto space-y-6">
          {profile && (
            <Card className="flex flex-wrap items-center justify-between gap-3" padding="p-4">
              <div className="flex items-center gap-3">
                <div className="h-10 w-10 rounded-xl bg-[#F0F5F2] text-[#446554] flex items-center justify-center">
                  <Stethoscope className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-[#222629]">{profile.email}</p>
                  <p className="text-xs text-[#5A626A]">
                    Verification status is managed outside self-editing.
                  </p>
                </div>
              </div>
              {profile.verification_status === 'verified' ? (
                <Badge tone="sage">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  <span>Verified</span>
                </Badge>
              ) : (
                <Badge tone="amber">
                  <Clock className="h-3.5 w-3.5" />
                  <span>
                    {profile.verification_status === 'rejected'
                      ? 'Verification Declined'
                      : 'Pending Verification'}
                  </span>
                </Badge>
              )}
            </Card>
          )}

          <Card>
            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-800">
                  {error}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    Full Name *
                  </label>
                  <input
                    type="text"
                    required
                    value={form.full_name}
                    onChange={(e) => setForm((p) => ({ ...p, full_name: e.target.value }))}
                    className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    Qualifications *
                  </label>
                  <input
                    type="text"
                    required
                    value={form.qualifications}
                    onChange={(e) => setForm((p) => ({ ...p, qualifications: e.target.value }))}
                    placeholder="e.g., M.Phil Clinical Psychology, RCI Registered"
                    className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-[#222629] mb-1">
                  Specializations (comma-separated)
                </label>
                <input
                  type="text"
                  value={form.specializations_text}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, specializations_text: e.target.value }))
                  }
                  placeholder="CBT, Anxiety, Depression, Stress Management"
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-[#222629] mb-1">
                  Professional Description *
                </label>
                <textarea
                  rows={4}
                  required
                  value={form.professional_description}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, professional_description: e.target.value }))
                  }
                  placeholder="Describe your background, therapeutic approach, and who you support."
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    License / Registration Number
                  </label>
                  <input
                    type="text"
                    value={form.license_number}
                    onChange={(e) => setForm((p) => ({ ...p, license_number: e.target.value }))}
                    placeholder="Optional credential reference"
                    className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    Availability
                  </label>
                  <input
                    type="text"
                    value={form.availability}
                    onChange={(e) => setForm((p) => ({ ...p, availability: e.target.value }))}
                    placeholder="e.g., Mon–Fri, 10:00 AM – 6:00 PM IST"
                    className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    Country Code
                  </label>
                  <select
                    value={form.professional_phone_country_code}
                    onChange={(e) =>
                      setForm((p) => ({ ...p, professional_phone_country_code: e.target.value }))
                    }
                    className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                  >
                    {COUNTRY_CODES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    Professional Contact Number
                  </label>
                  <input
                    type="tel"
                    value={form.professional_phone_number}
                    onChange={(e) =>
                      setForm((p) => ({ ...p, professional_phone_number: e.target.value }))
                    }
                    placeholder="Optional professional phone number"
                    className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="space-y-2.5 pt-1">
                <label className="flex items-start gap-2.5 text-xs text-[#222629] cursor-pointer p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
                  <input
                    type="checkbox"
                    checked={form.share_contact_number}
                    onChange={(e) =>
                      setForm((p) => ({ ...p, share_contact_number: e.target.checked }))
                    }
                    className="mt-0.5 rounded border-[#C3D8CB] text-[#446554]"
                  />
                  <span>
                    <strong>Share Professional Contact Number:</strong> When enabled, connected and
                    directory users can view your professional phone number and use click-to-call.
                    When disabled, your number remains completely private.
                  </span>
                </label>

                <label className="flex items-start gap-2.5 text-xs text-[#222629] cursor-pointer p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
                  <input
                    type="checkbox"
                    checked={form.is_accepting_patients}
                    onChange={(e) =>
                      setForm((p) => ({ ...p, is_accepting_patients: e.target.checked }))
                    }
                    className="mt-0.5 rounded border-[#C3D8CB] text-[#446554]"
                  />
                  <span>
                    <strong>Accepting New Patient Connections:</strong> Show my profile in the
                    registered therapist directory so users can request a connection.
                  </span>
                </label>
              </div>

              <Button type="submit" disabled={saving}>
                <Save className="h-4 w-4" />
                <span>{saving ? 'Saving...' : 'Save Professional Profile'}</span>
              </Button>
            </form>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
