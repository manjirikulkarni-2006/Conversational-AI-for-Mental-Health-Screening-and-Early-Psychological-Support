import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Brain,
  Download,
  Edit3,
  Lock,
  Phone,
  PhoneCall,
  Plus,
  Save,
  Shield,
  ShieldAlert,
  Trash2,
  User,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { profileService } from '../services/profileService';
import { emergencyService } from '../services/emergencyService';
import { getErrorMessage } from '../services/api';

export default function Profile() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = searchParams.get('tab') || 'profile';
  const [tab, setTab] = useState(initialTab);

  const [profileForm, setProfileForm] = useState({ full_name: '', email: '' });
  const [prefs, setPrefs] = useState(null);
  const [memories, setMemories] = useState([]);
  const [newMemory, setNewMemory] = useState('');
  const [contacts, setContacts] = useState([]);
  const [editingContactId, setEditingContactId] = useState(null);
  const [contactForm, setContactForm] = useState({
    name: '',
    relationship: '',
    country_code: '+91',
    primary_phone: '',
    alternative_phone: '',
    notes: '',
    consent_confirmed: false,
  });
  const [savingContact, setSavingContact] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const { updateUser, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const loadAll = async () => {
    setLoading(true);
    try {
      const [prof, prefData, memData, ecData] = await Promise.all([
        profileService.getProfile(),
        profileService.getPreferences(),
        profileService.getMemories(),
        emergencyService.list(),
      ]);
      setProfileForm({ full_name: prof.full_name, email: prof.email });
      setPrefs(prefData);
      setMemories(memData.memories || []);
      setContacts(ecData || []);
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load profile settings.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  useEffect(() => {
    const t = searchParams.get('tab');
    if (t) setTab(t);
  }, [searchParams]);

  const handleTabChange = (next) => {
    setTab(next);
    setSearchParams({ tab: next });
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await profileService.updateProfile(profileForm);
      updateUser(updated);
      showToast('Profile updated successfully.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to update profile.'), 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleTogglePref = async (field, value) => {
    try {
      const updated = await profileService.updatePreferences({ [field]: value });
      setPrefs(updated);
      showToast('Preference saved.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not update preference.'), 'error');
    }
  };

  const handleAddMemory = async (e) => {
    e.preventDefault();
    if (!newMemory.trim()) return;
    try {
      const created = await profileService.addMemory({
        summary: newMemory.trim(),
        key_concerns: [],
      });
      setMemories((prev) => [created, ...prev]);
      setNewMemory('');
      showToast('Memory note saved.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Enable conversation memory first to save notes.'), 'error');
    }
  };

  const handleDeleteMemory = async (id) => {
    try {
      await profileService.deleteMemory(id);
      setMemories((prev) => prev.filter((m) => m.id !== id));
      showToast('Memory summary deleted.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not delete memory.'), 'error');
    }
  };

  const handleExportData = async () => {
    try {
      const data = await profileService.exportData();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `mindcare-ai-export-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      showToast('Your data export has downloaded.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to export account data.'), 'error');
    }
  };

  const resetContactForm = () => {
    setEditingContactId(null);
    setContactForm({
      name: '',
      relationship: '',
      country_code: '+91',
      primary_phone: '',
      alternative_phone: '',
      notes: '',
      consent_confirmed: false,
    });
  };

  const handleSaveContact = async (e) => {
    e.preventDefault();
    if (!contactForm.consent_confirmed) {
      showToast('Please confirm consent before saving an emergency contact.', 'error');
      return;
    }
    setSavingContact(true);
    try {
      const payload = {
        name: contactForm.name.trim(),
        relationship: contactForm.relationship.trim(),
        country_code: contactForm.country_code.trim(),
        primary_phone: contactForm.primary_phone.trim(),
        alternative_phone: contactForm.alternative_phone.trim() || null,
        notes: contactForm.notes.trim() || null,
        consent_confirmed: true,
      };
      if (editingContactId) {
        const updated = await emergencyService.update(editingContactId, payload);
        setContacts((prev) => prev.map((c) => (c.id === editingContactId ? updated : c)));
        showToast('Emergency contact updated.', 'success');
      } else {
        const created = await emergencyService.create(payload);
        setContacts((prev) => [...prev, created]);
        showToast('Emergency contact added privately.', 'success');
      }
      resetContactForm();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not save emergency contact.'), 'error');
    } finally {
      setSavingContact(false);
    }
  };

  const handleEditContact = (c) => {
    setEditingContactId(c.id);
    setContactForm({
      name: c.name,
      relationship: c.relationship,
      country_code: c.country_code,
      primary_phone: c.primary_phone,
      alternative_phone: c.alternative_phone || '',
      notes: c.notes || '',
      consent_confirmed: Boolean(c.consent_confirmed),
    });
  };

  const handleDeleteContact = async (id) => {
    try {
      await emergencyService.remove(id);
      setContacts((prev) => prev.filter((c) => c.id !== id));
      if (editingContactId === id) resetContactForm();
      showToast('Emergency contact removed.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not delete emergency contact.'), 'error');
    }
  };

  const handleDeleteAccount = async () => {
    try {
      await profileService.deleteAccount();
      await logout();
      showToast('Account permanently deleted.', 'info');
      navigate('/register');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to delete account.'), 'error');
    }
  };

  return (
    <AppShell
      title="Profile & Privacy"
      description="Manage your account details, consent-controlled AI memory, and personal data."
    >
      {loading ? (
        <LoadingSpinner label="Loading profile & privacy settings..." />
      ) : (
        <div className="max-w-4xl mx-auto space-y-6">
          {/* Tabs */}
          <div className="flex flex-wrap gap-2">
            {[
              { id: 'profile', label: 'Profile Details', icon: User },
              { id: 'emergency', label: 'Emergency Contact', icon: Phone },
              { id: 'privacy', label: 'Privacy & Consent', icon: Shield },
              { id: 'memory', label: 'Conversation Memory', icon: Brain },
            ].map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleTabChange(item.id)}
                  className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium border cursor-pointer transition-colors ${
                    active
                      ? 'bg-[#65558F] text-white border-[#65558F]'
                      : 'bg-white text-[#5A626A] border-[#E5E1D8] hover:bg-[#FAF9F6]'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>

          {tab === 'profile' && (
            <div className="space-y-6">
              <Card>
                <h2 className="text-base font-semibold text-[#222629] mb-4">Account Information</h2>
                <form onSubmit={handleSaveProfile} className="space-y-4 max-w-lg">
                  <div>
                    <label className="block text-sm font-medium text-[#222629] mb-1">
                      Full Name
                    </label>
                    <input
                      type="text"
                      required
                      value={profileForm.full_name}
                      onChange={(e) =>
                        setProfileForm((p) => ({ ...p, full_name: e.target.value }))
                      }
                      className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-[#222629] mb-1">
                      Email Address
                    </label>
                    <input
                      type="email"
                      required
                      value={profileForm.email}
                      onChange={(e) => setProfileForm((p) => ({ ...p, email: e.target.value }))}
                      className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2.5 text-sm"
                    />
                  </div>
                  <Button type="submit" disabled={saving}>
                    <Save className="h-4 w-4" />
                    <span>{saving ? 'Saving...' : 'Save Changes'}</span>
                  </Button>
                </form>
              </Card>

              <Card className="border-rose-200 bg-rose-50/40">
                <h3 className="text-base font-semibold text-[#222629] mb-2">
                  Data Portability &amp; Account Deletion
                </h3>
                <p className="text-xs sm:text-sm text-[#5A626A] mb-4">
                  Download a complete JSON copy of your mood logs, screenings, CBT sessions, and
                  conversations, or permanently erase your account.
                </p>
                <div className="flex flex-wrap gap-3">
                  <Button variant="outline" onClick={handleExportData}>
                    <Download className="h-4 w-4" />
                    <span>Export My Data (JSON)</span>
                  </Button>
                  {!confirmDelete ? (
                    <Button variant="danger" onClick={() => setConfirmDelete(true)}>
                      <Trash2 className="h-4 w-4" />
                      <span>Delete Account</span>
                    </Button>
                  ) : (
                    <div className="flex items-center gap-2">
                      <Button variant="danger" onClick={handleDeleteAccount}>
                        Confirm Permanent Deletion
                      </Button>
                      <Button variant="outline" onClick={() => setConfirmDelete(false)}>
                        Cancel
                      </Button>
                    </div>
                  )}
                </div>
              </Card>
            </div>
          )}

          {tab === 'emergency' && (
            <div className="space-y-6">
              <Card className="border-[#D7CCE9] bg-[#F5F3FC]/40">
                <div className="flex items-start gap-3">
                  <div className="h-9 w-9 rounded-xl bg-[#EAE4F7] text-[#55477B] flex items-center justify-center shrink-0">
                    <ShieldAlert className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="text-base font-semibold text-[#222629]">
                      Private Emergency &amp; Guardian Contact
                    </h2>
                    <p className="text-xs text-[#5A626A] mt-1 leading-relaxed">
                      Store trusted guardian or family contact numbers for your own quick calling access.
                      These details are <strong>strictly private</strong>, hidden from therapists, and
                      MindCare AI will <strong>never</strong> automatically call or notify anyone based on
                      your AI chats or screening scores.
                    </p>
                  </div>
                </div>
              </Card>

              <Card>
                <h3 className="text-sm font-semibold text-[#222629] mb-4">
                  {editingContactId ? 'Edit Emergency Contact' : 'Add Emergency / Guardian Contact'}
                </h3>
                <form onSubmit={handleSaveContact} className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Contact Name *
                      </label>
                      <input
                        type="text"
                        required
                        value={contactForm.name}
                        onChange={(e) => setContactForm((p) => ({ ...p, name: e.target.value }))}
                        placeholder="e.g., Sunita Kulkarni"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Relationship *
                      </label>
                      <input
                        type="text"
                        required
                        value={contactForm.relationship}
                        onChange={(e) =>
                          setContactForm((p) => ({ ...p, relationship: e.target.value }))
                        }
                        placeholder="e.g., Mother, Guardian, Partner, Friend"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Country Code *
                      </label>
                      <input
                        type="text"
                        required
                        value={contactForm.country_code}
                        onChange={(e) =>
                          setContactForm((p) => ({ ...p, country_code: e.target.value }))
                        }
                        placeholder="+91"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Primary Mobile Number *
                      </label>
                      <input
                        type="tel"
                        required
                        value={contactForm.primary_phone}
                        onChange={(e) =>
                          setContactForm((p) => ({ ...p, primary_phone: e.target.value }))
                        }
                        placeholder="9876543210"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Alternative Number (Optional)
                      </label>
                      <input
                        type="tel"
                        value={contactForm.alternative_phone}
                        onChange={(e) =>
                          setContactForm((p) => ({ ...p, alternative_phone: e.target.value }))
                        }
                        placeholder="Optional backup number"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-[#222629] mb-1">
                      Personal Note (Optional)
                    </label>
                    <input
                      type="text"
                      value={contactForm.notes}
                      onChange={(e) => setContactForm((p) => ({ ...p, notes: e.target.value }))}
                      placeholder="e.g., Available evenings after 6 PM"
                      className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                    />
                  </div>

                  <label className="flex items-start gap-2.5 p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] text-xs text-[#222629] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={contactForm.consent_confirmed}
                      onChange={(e) =>
                        setContactForm((p) => ({ ...p, consent_confirmed: e.target.checked }))
                      }
                      className="mt-0.5 rounded border-[#D7CCE9] text-[#65558F]"
                    />
                    <span>
                      <strong>Consent Confirmation:</strong> I confirm this contact&apos;s details are
                      saved solely for my personal, user-initiated calling. MindCare AI will keep
                      this private from therapists and will not auto-contact them.
                    </span>
                  </label>

                  <div className="flex flex-wrap gap-2">
                    <Button type="submit" disabled={savingContact}>
                      <Save className="h-4 w-4" />
                      <span>
                        {savingContact
                          ? 'Saving...'
                          : editingContactId
                          ? 'Update Contact'
                          : 'Save Emergency Contact'}
                      </span>
                    </Button>
                    {editingContactId && (
                      <Button type="button" variant="outline" onClick={resetContactForm}>
                        Cancel Edit
                      </Button>
                    )}
                  </div>
                </form>
              </Card>

              <div className="space-y-3">
                <h3 className="text-sm font-semibold text-[#222629]">
                  Saved Emergency Contacts ({contacts.length})
                </h3>
                {contacts.length === 0 ? (
                  <EmptyState
                    icon={Phone}
                    title="No emergency contacts saved yet"
                    description="Add a trusted family member, friend, or guardian above for quick personal access."
                  />
                ) : (
                  contacts.map((c) => {
                    const cleanPrimary = `${c.country_code}${c.primary_phone}`.replace(/[\s()-]/g, '');
                    const cleanAlt = c.alternative_phone
                      ? `${c.country_code}${c.alternative_phone}`.replace(/[\s()-]/g, '')
                      : null;
                    return (
                      <Card key={c.id} padding="p-4">
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <p className="text-sm font-semibold text-[#222629]">{c.name}</p>
                              <Badge tone="lavender">{c.relationship}</Badge>
                              <Badge tone="sage">Private · Hidden from Therapists</Badge>
                            </div>
                            <p className="text-xs text-[#5A626A]">
                              Primary: <strong className="text-[#222629]">{c.country_code} {c.primary_phone}</strong>
                              {c.alternative_phone && (
                                <>
                                  {' · '}Alt:{' '}
                                  <strong className="text-[#222629]">
                                    {c.country_code} {c.alternative_phone}
                                  </strong>
                                </>
                              )}
                            </p>
                            {c.notes && <p className="text-xs text-[#5A626A] italic">{c.notes}</p>}
                          </div>

                          <div className="flex flex-wrap items-center gap-2 shrink-0">
                            <a
                              href={`tel:${cleanPrimary}`}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#446554] hover:bg-[#375345] text-white text-xs font-semibold transition-colors"
                            >
                              <PhoneCall className="h-3.5 w-3.5" />
                              <span>Call Primary</span>
                            </a>
                            {cleanAlt && (
                              <a
                                href={`tel:${cleanAlt}`}
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#F0F5F2] hover:bg-[#DFEAE3] text-[#375345] border border-[#C3D8CB] text-xs font-semibold transition-colors"
                              >
                                <PhoneCall className="h-3.5 w-3.5" />
                                <span>Call Alt</span>
                              </a>
                            )}
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => handleEditContact(c)}
                            >
                              <Edit3 className="h-3.5 w-3.5" />
                              <span>Edit</span>
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => handleDeleteContact(c.id)}
                              className="text-rose-700 hover:bg-rose-50"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        </div>
                      </Card>
                    );
                  })
                )}
              </div>
            </div>
          )}

          {tab === 'privacy' && prefs && (
            <Card>
              <div className="flex items-center gap-2 mb-4">
                <Lock className="h-5 w-5 text-[#65558F]" />
                <h2 className="text-base font-semibold text-[#222629]">
                  Consent &amp; AI Context Controls
                </h2>
              </div>

              <div className="space-y-4">
                {[
                  {
                    field: 'memory_enabled',
                    title: 'Consent-Controlled Conversation Memory',
                    desc: 'When enabled, MindCare AI stores brief conversation summaries so follow-up chats feel continuous. When disabled, no persistent memory is used in AI generation.',
                    value: prefs.memory_enabled,
                  },
                  {
                    field: 'allow_mood_context',
                    title: 'Share Recent Mood Logs with AI Support Chat',
                    desc: 'Allow the chatbot to reference your recent mood check-ins for context-aware support.',
                    value: prefs.allow_mood_context,
                  },
                  {
                    field: 'allow_assessment_context',
                    title: 'Share Recent PHQ-9 / GAD-7 Summaries with AI Support Chat',
                    desc: 'Allow the chatbot to note your latest completed screening ranges to tailor recommendations.',
                    value: prefs.allow_assessment_context,
                  },
                  {
                    field: 'show_rag_sources',
                    title: 'Show Evidence-Informed Knowledge Sources in Chat',
                    desc: 'Display source titles and excerpts retrieved from the curated knowledge base.',
                    value: prefs.show_rag_sources,
                  },
                ].map((item) => (
                  <div
                    key={item.field}
                    className="flex items-start justify-between gap-4 p-4 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]"
                  >
                    <div>
                      <p className="text-sm font-semibold text-[#222629]">{item.title}</p>
                      <p className="text-xs text-[#5A626A] mt-0.5 leading-relaxed">{item.desc}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleTogglePref(item.field, !item.value)}
                      className={`px-3.5 py-1.5 rounded-full text-xs font-semibold shrink-0 cursor-pointer transition-colors ${
                        item.value
                          ? 'bg-[#446554] text-white'
                          : 'bg-[#E5E1D8] text-[#4C535A]'
                      }`}
                    >
                      {item.value ? 'Enabled' : 'Disabled'}
                    </button>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {tab === 'memory' && prefs && (
            <div className="space-y-5">
              <Card>
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-base font-semibold text-[#222629]">
                        Saved Conversation Memories
                      </h2>
                      <Badge tone={prefs.memory_enabled ? 'sage' : 'neutral'}>
                        {prefs.memory_enabled ? 'Memory Active' : 'Memory Paused'}
                      </Badge>
                    </div>
                    <p className="text-xs text-[#5A626A] mt-1">
                      Review, add, or delete saved summaries used for personalized follow-ups.
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant={prefs.memory_enabled ? 'outline' : 'sage'}
                    onClick={() => handleTogglePref('memory_enabled', !prefs.memory_enabled)}
                  >
                    {prefs.memory_enabled ? 'Disable Memory' : 'Enable Memory'}
                  </Button>
                </div>

                {prefs.memory_enabled && (
                  <form onSubmit={handleAddMemory} className="mt-4 flex gap-2">
                    <input
                      type="text"
                      value={newMemory}
                      onChange={(e) => setNewMemory(e.target.value)}
                      placeholder="Add a personal context note (e.g., Preparing for final exams this month)"
                      className="flex-1 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                    />
                    <Button type="submit" size="sm">
                      <Plus className="h-4 w-4" />
                      <span>Add Note</span>
                    </Button>
                  </form>
                )}
              </Card>

              {memories.length === 0 ? (
                <EmptyState
                  icon={Brain}
                  title="No saved conversation memories"
                  description={
                    prefs.memory_enabled
                      ? 'Brief summaries from your AI Support Chat sessions will appear here.'
                      : 'Conversation memory is currently disabled. Enable it anytime to retain helpful context.'
                  }
                />
              ) : (
                <div className="space-y-3">
                  {memories.map((mem) => (
                    <Card key={mem.id} padding="p-4">
                      <div className="flex items-start justify-between gap-4">
                        <div className="space-y-1.5">
                          <p className="text-sm text-[#222629] leading-relaxed">{mem.summary}</p>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <Badge tone="neutral">{mem.source_type.replace('_', ' ')}</Badge>
                            {(mem.key_concerns || []).map((c) => (
                              <Badge key={c} tone="lavender">
                                {c}
                              </Badge>
                            ))}
                            <span className="text-[11px] text-[#5A626A]">
                              Updated {new Date(mem.updated_at).toLocaleString()}
                            </span>
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleDeleteMemory(mem.id)}
                          className="p-1.5 rounded-lg text-[#5A626A] hover:text-rose-600 hover:bg-rose-50 cursor-pointer"
                          aria-label="Delete memory"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
