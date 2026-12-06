import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Edit3,
  Lock,
  PhoneCall,
  Plus,
  ShieldAlert,
  Trash2,
  UserCheck,
} from 'lucide-react';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from './UI';
import { emergencyContactService } from '../../services/emergencyContactService';
import { getErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';

const RELATIONSHIP_OPTIONS = [
  'Parent',
  'Spouse / Partner',
  'Sibling',
  'Guardian',
  'Friend',
  'Relative',
  'Other',
];

const COUNTRY_CODES = [
  { code: '+91', label: '+91 (India)' },
  { code: '+1', label: '+1 (US / Canada)' },
  { code: '+44', label: '+44 (UK)' },
  { code: '+61', label: '+61 (Australia)' },
  { code: '+971', label: '+971 (UAE)' },
];

const EMPTY_FORM = {
  full_name: '',
  relationship: 'Parent',
  country_code: '+91',
  mobile_number: '',
  alt_country_code: '+91',
  alt_mobile_number: '',
  authorization_confirmed: false,
  is_primary: true,
};

export function EmergencyContactManager() {
  const [contacts, setContacts] = useState([]);
  const [privacyNotice, setPrivacyNotice] = useState('');
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');

  const { showToast } = useToast();

  const loadContacts = async () => {
    setLoading(true);
    try {
      const data = await emergencyContactService.list();
      setContacts(data.contacts || []);
      setPrivacyNotice(data.privacy_notice || '');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load emergency contacts.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadContacts();
  }, []);

  const openAddForm = () => {
    setEditingId(null);
    setForm({ ...EMPTY_FORM, is_primary: contacts.length === 0 });
    setFormError('');
    setShowForm(true);
  };

  const openEditForm = (contact) => {
    setEditingId(contact.id);
    setForm({
      full_name: contact.full_name,
      relationship: contact.relationship,
      country_code: contact.country_code,
      mobile_number: contact.mobile_number,
      alt_country_code: contact.alt_country_code || contact.country_code || '+91',
      alt_mobile_number: contact.alt_mobile_number || '',
      authorization_confirmed: Boolean(contact.authorization_confirmed),
      is_primary: Boolean(contact.is_primary),
    });
    setFormError('');
    setShowForm(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');

    const cleanedDigits = form.mobile_number.replace(/[\s\-()]+/g, '');
    if (!/^\d{7,15}$/.test(cleanedDigits)) {
      setFormError('Please enter a valid mobile number (7 to 15 digits).');
      return;
    }
    if (form.alt_mobile_number.trim()) {
      const altDigits = form.alt_mobile_number.replace(/[\s\-()]+/g, '');
      if (!/^\d{7,15}$/.test(altDigits)) {
        setFormError('Alternative contact number must contain 7 to 15 digits.');
        return;
      }
    }
    if (!form.authorization_confirmed) {
      setFormError('Please confirm that you are authorized to provide these contact details.');
      return;
    }

    setSaving(true);
    try {
      const payload = {
        full_name: form.full_name.trim(),
        relationship: form.relationship.trim(),
        country_code: form.country_code.trim(),
        mobile_number: cleanedDigits,
        alt_country_code: form.alt_mobile_number.trim() ? form.alt_country_code.trim() : null,
        alt_mobile_number: form.alt_mobile_number.trim()
          ? form.alt_mobile_number.replace(/[\s\-()]+/g, '')
          : null,
        authorization_confirmed: form.authorization_confirmed,
        is_primary: form.is_primary,
      };

      if (editingId) {
        await emergencyContactService.update(editingId, payload);
        showToast('Emergency contact updated.', 'success');
      } else {
        await emergencyContactService.create(payload);
        showToast('Emergency contact saved privately.', 'success');
      }
      setShowForm(false);
      setEditingId(null);
      await loadContacts();
    } catch (err) {
      setFormError(getErrorMessage(err, 'Could not save emergency contact.'));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id) => {
    try {
      await emergencyContactService.remove(id);
      setContacts((prev) => prev.filter((c) => c.id !== id));
      showToast('Emergency contact deleted.', 'info');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not delete emergency contact.'), 'error');
    }
  };

  if (loading) {
    return <LoadingSpinner label="Loading emergency contacts..." />;
  }

  return (
    <div className="space-y-5">
      {/* Privacy & Usage Explanation */}
      <Card className="bg-[#F5F3FC]/70 border-[#D7CCE9]">
        <div className="flex items-start gap-3">
          <div className="h-9 w-9 rounded-xl bg-white text-[#65558F] border border-[#D7CCE9] flex items-center justify-center shrink-0">
            <Lock className="h-4.5 w-4.5" />
          </div>
          <div className="space-y-1">
            <h2 className="text-sm font-semibold text-[#222629]">
              How Your Emergency / Guardian Contacts Are Used
            </h2>
            <p className="text-xs text-[#5A626A] leading-relaxed">
              {privacyNotice ||
                'Emergency contacts are stored privately for your own quick-call access. They remain hidden from therapists by default, are never accessible to the AI chatbot, and MindCare AI never automatically contacts anyone on your behalf.'}
            </p>
          </div>
        </div>
      </Card>

      {/* Header + Add Button */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-[#222629]">Saved Emergency Contacts</h3>
          <p className="text-xs text-[#5A626A]">
            Keep a trusted person&apos;s number handy for your own user-initiated call if needed.
          </p>
        </div>
        {!showForm && contacts.length < 5 && (
          <Button size="sm" onClick={openAddForm}>
            <Plus className="h-4 w-4" />
            <span>Add Emergency Contact</span>
          </Button>
        )}
      </div>

      {/* Add / Edit Form */}
      {showForm && (
        <Card className="border-[#D7CCE9]">
          <h4 className="text-sm font-semibold text-[#222629] mb-4">
            {editingId ? 'Edit Emergency / Guardian Contact' : 'Add Emergency / Guardian Contact'}
          </h4>
          <form onSubmit={handleSubmit} className="space-y-4">
            {formError && (
              <div className="rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-xs text-rose-800">
                {formError}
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
                  placeholder="Trusted person's full name"
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-[#222629] mb-1">
                  Relationship *
                </label>
                <select
                  value={form.relationship}
                  onChange={(e) => setForm((p) => ({ ...p, relationship: e.target.value }))}
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                >
                  {RELATIONSHIP_OPTIONS.map((rel) => (
                    <option key={rel} value={rel}>
                      {rel}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-medium text-[#222629] mb-1">
                  Country Code *
                </label>
                <select
                  value={form.country_code}
                  onChange={(e) => setForm((p) => ({ ...p, country_code: e.target.value }))}
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                >
                  {COUNTRY_CODES.map((c) => (
                    <option key={c.code} value={c.code}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-[#222629] mb-1">
                  Mobile Number *
                </label>
                <input
                  type="tel"
                  required
                  value={form.mobile_number}
                  onChange={(e) => setForm((p) => ({ ...p, mobile_number: e.target.value }))}
                  placeholder="10-digit mobile number"
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-medium text-[#5A626A] mb-1">
                  Alt Country Code (Optional)
                </label>
                <select
                  value={form.alt_country_code}
                  onChange={(e) => setForm((p) => ({ ...p, alt_country_code: e.target.value }))}
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                >
                  {COUNTRY_CODES.map((c) => (
                    <option key={c.code} value={c.code}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-[#5A626A] mb-1">
                  Alternative Contact Number (Optional)
                </label>
                <input
                  type="tel"
                  value={form.alt_mobile_number}
                  onChange={(e) => setForm((p) => ({ ...p, alt_mobile_number: e.target.value }))}
                  placeholder="Optional backup number"
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                />
              </div>
            </div>

            <div className="space-y-2.5 pt-1">
              <label className="flex items-start gap-2.5 text-xs text-[#222629] cursor-pointer p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
                <input
                  type="checkbox"
                  checked={form.authorization_confirmed}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, authorization_confirmed: e.target.checked }))
                  }
                  className="mt-0.5 rounded border-[#D7CCE9] text-[#65558F]"
                />
                <span>
                  <strong>Authorization Confirmation (Required):</strong> I confirm that I am
                  authorized to provide this person&apos;s contact details for my personal emergency
                  reference.
                </span>
              </label>

              <label className="flex items-center gap-2 text-xs text-[#5A626A] cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.is_primary}
                  onChange={(e) => setForm((p) => ({ ...p, is_primary: e.target.checked }))}
                  className="rounded border-[#D7CCE9] text-[#65558F]"
                />
                <span>Set as primary emergency contact</span>
              </label>
            </div>

            <div className="flex flex-wrap gap-2.5">
              <Button type="submit" disabled={saving}>
                <UserCheck className="h-4 w-4" />
                <span>{saving ? 'Saving...' : editingId ? 'Update Contact' : 'Save Contact'}</span>
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  setShowForm(false);
                  setEditingId(null);
                }}
              >
                Cancel
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* List */}
      {contacts.length === 0 && !showForm ? (
        <EmptyState
          icon={ShieldAlert}
          title="No emergency contact saved yet"
          description="Adding a trusted contact lets you keep their number readily available for user-initiated calling during tough moments."
          action={
            <Button size="sm" onClick={openAddForm}>
              <Plus className="h-4 w-4" />
              <span>Add Emergency Contact</span>
            </Button>
          }
        />
      ) : (
        <div className="space-y-3">
          {contacts.map((c) => (
            <Card key={c.id} padding="p-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-[#222629]">{c.full_name}</span>
                    <Badge tone="lavender">{c.relationship}</Badge>
                    {c.is_primary && <Badge tone="sage">Primary</Badge>}
                    {c.authorization_confirmed && (
                      <Badge tone="neutral">
                        <CheckCircle2 className="h-3 w-3 text-[#446554]" />
                        <span>Authorized</span>
                      </Badge>
                    )}
                  </div>
                  <p className="text-sm text-[#222629] font-medium">
                    {c.country_code} {c.mobile_number}
                  </p>
                  {c.alt_mobile_number && (
                    <p className="text-xs text-[#5A626A]">
                      Alternative: {c.alt_country_code} {c.alt_mobile_number}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <a
                    href={`tel:${c.dial_number}`}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#446554] hover:bg-[#375345] text-white text-xs font-medium transition-colors"
                  >
                    <PhoneCall className="h-3.5 w-3.5" />
                    <span>Call Contact</span>
                  </a>
                  {c.alt_dial_number && (
                    <a
                      href={`tel:${c.alt_dial_number}`}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#F0F5F2] hover:bg-[#DFEAE3] text-[#375345] border border-[#C3D8CB] text-xs font-medium transition-colors"
                    >
                      <PhoneCall className="h-3.5 w-3.5" />
                      <span>Call Alt</span>
                    </a>
                  )}
                  <Button variant="outline" size="sm" onClick={() => openEditForm(c)}>
                    <Edit3 className="h-3.5 w-3.5" />
                    <span>Edit</span>
                  </Button>
                  <button
                    type="button"
                    onClick={() => handleDelete(c.id)}
                    className="p-2 rounded-xl text-[#5A626A] hover:text-rose-600 hover:bg-rose-50 cursor-pointer"
                    aria-label="Delete emergency contact"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
