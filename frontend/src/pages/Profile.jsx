import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Brain,
  Download,
  Lock,
  PhoneCall,
  Plus,
  Save,
  Shield,
  Trash2,
  User,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { EmergencyContactManager } from '../components/common/EmergencyContactManager';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { profileService } from '../services/profileService';
import { getErrorMessage } from '../services/api';
import { formatDateTime } from '../utils/dateTime';
export default function Profile() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = searchParams.get('tab') || 'profile';
  const [tab, setTab] = useState(initialTab);

  const [profileForm, setProfileForm] = useState({ full_name: '', email: '' });
  const [prefs, setPrefs] = useState(null);
  const [memories, setMemories] = useState([]);
  const [newMemory, setNewMemory] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const { updateUser, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const loadAll = async () => {
    setLoading(true);
    try {
      const [prof, prefData, memData] = await Promise.all([
        profileService.getProfile(),
        profileService.getPreferences(),
        profileService.getMemories(),
      ]);
      setProfileForm({ full_name: prof.full_name, email: prof.email });
      setPrefs(prefData);
      setMemories(memData.memories || []);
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
              { id: 'emergency', label: 'Emergency Contact', icon: PhoneCall },
              { id: 'privacy', label: 'Privacy & Preferences', icon: Shield },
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

          {tab === 'emergency' && <EmergencyContactManager />}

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
                              Updated {formatDateTime(mem.updated_at)}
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
