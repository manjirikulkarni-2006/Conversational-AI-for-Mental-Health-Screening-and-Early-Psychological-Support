import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertOctagon,
  Check,
  CheckCircle2,
  Copy,
  HeartHandshake,
  Lock,
  MessageSquare,
  PhoneCall,
  Plus,
  Send,
  ShieldAlert,
  UserPlus,
} from 'lucide-react';
import { Badge, Button } from './UI';
import { chatService } from '../../services/chatService';
import { emergencyContactService } from '../../services/emergencyContactService';
import { getErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';

const DEFAULT_HELPLINES = [
  {
    name: 'Tele-MANAS (Government of India)',
    contact: '14416',
    description: '24/7 toll-free mental health support in India (also 1800-891-4416).',
    region: 'India',
  },
  {
    name: 'Emergency Services',
    contact: '112',
    description: 'Immediate emergency assistance in India for medical or life-threatening situations.',
    region: 'India',
  },
  {
    name: 'KIRAN Mental Health Helpline',
    contact: '1800-599-0019',
    description: '24/7 toll-free mental health helpline across India.',
    region: 'India',
  },
];

const DEFAULT_CHECKIN_OPTIONS = [
  { id: 'safe', label: 'Yes, I am safe right now.' },
  { id: 'unsure', label: "I'm not sure." },
  { id: 'immediate_danger', label: 'No, I may be in immediate danger.' },
];

const DEFAULT_PREPARED_MESSAGE =
  "I'm going through a difficult time right now and could really use your support. Can you please call me or stay with me for a while?";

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

function renderFormattedText(text) {
  if (!text) return null;
  return text.split('\n').map((line, lineIdx) => {
    const parts = line.split(/(\*\*[^*]+\*\*)/g);
    return (
      <React.Fragment key={lineIdx}>
        {parts.map((part, idx) => {
          if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
            return (
              <strong key={idx} className="font-semibold text-[#222629]">
                {part.slice(2, -2)}
              </strong>
            );
          }
          return <React.Fragment key={idx}>{part}</React.Fragment>;
        })}
        {lineIdx < text.split('\n').length - 1 && <br />}
      </React.Fragment>
    );
  });
}

async function copyTextToClipboard(value) {
  if (navigator?.clipboard?.writeText) {
    await navigator.clipboard.writeText(value);
    return true;
  }
  const textarea = document.createElement('textarea');
  textarea.value = value;
  textarea.setAttribute('readonly', '');
  textarea.style.position = 'fixed';
  textarea.style.opacity = '0';
  document.body.appendChild(textarea);
  textarea.select();
  const ok = document.execCommand('copy');
  document.body.removeChild(textarea);
  if (!ok) {
    throw new Error('Clipboard unavailable');
  }
  return true;
}

export function CrisisSupportPanel({
  conversationId,
  message,
  isLatestSafety = true,
  contacts = [],
  contactsLoading = false,
  onContactsUpdated,
  onCheckinUpdated,
}) {
  const meta = message?.safety_metadata || {};
  const resources =
    meta.resources && meta.resources.length > 0 ? meta.resources : DEFAULT_HELPLINES;
  const checkinQuestion = meta.checkin_question || 'Are you safe right now?';
  const checkinOptions =
    meta.checkin_options && meta.checkin_options.length > 0
      ? meta.checkin_options
      : DEFAULT_CHECKIN_OPTIONS;

  const [submittingCheckin, setSubmittingCheckin] = useState(false);
  const [copiedNumber, setCopiedNumber] = useState(null);

  const [selectedContactId, setSelectedContactId] = useState(null);
  const [confirmCallPending, setConfirmCallPending] = useState(false);
  const [showMessageComposer, setShowMessageComposer] = useState(false);
  const [preparedMessage, setPreparedMessage] = useState(
    meta.prepared_contact_message || DEFAULT_PREPARED_MESSAGE
  );
  const [messageCopied, setMessageCopied] = useState(false);
  const [confirmSmsPending, setConfirmSmsPending] = useState(false);

  const [showAddContactForm, setShowAddContactForm] = useState(false);
  const [savingContact, setSavingContact] = useState(false);
  const [contactFormError, setContactFormError] = useState('');
  const [contactForm, setContactForm] = useState({
    full_name: '',
    relationship: 'Parent',
    country_code: '+91',
    mobile_number: '',
    authorization_confirmed: false,
  });

  const { showToast } = useToast();

  useEffect(() => {
    if (contacts.length > 0) {
      const stillExists = contacts.some((c) => c.id === selectedContactId);
      if (!stillExists) {
        const primary = contacts.find((c) => c.is_primary) || contacts[0];
        setSelectedContactId(primary.id);
      }
    } else {
      setSelectedContactId(null);
    }
  }, [contacts, selectedContactId]);

  const selectedContact = useMemo(
    () => contacts.find((c) => c.id === selectedContactId) || contacts[0] || null,
    [contacts, selectedContactId]
  );

  const checkinStatus = meta.checkin_status || null;
  const checkinGuidance = meta.checkin_guidance || null;
  const isImmediateDanger = checkinStatus === 'immediate_danger';

  const handleCopyNumber = async (contactNumber) => {
    try {
      await copyTextToClipboard(contactNumber);
      setCopiedNumber(contactNumber);
      showToast(`Copied ${contactNumber} to clipboard.`, 'success');
      setTimeout(() => {
        setCopiedNumber((prev) => (prev === contactNumber ? null : prev));
      }, 2200);
    } catch {
      showToast('Could not copy automatically. Please dial the number directly.', 'info');
    }
  };

  const handleSelectCheckin = async (optionId) => {
    if (!conversationId || !message?.id || submittingCheckin) return;
    setSubmittingCheckin(true);
    try {
      const res = await chatService.submitSafetyCheckin(conversationId, optionId, message.id);
      if (onCheckinUpdated) {
        onCheckinUpdated(res.message);
      }
      if (optionId === 'immediate_danger') {
        setShowMessageComposer(true);
      }
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not record safety check-in.'), 'error');
    } finally {
      setSubmittingCheckin(false);
    }
  };

  const handleCopyPreparedMessage = async () => {
    const text = preparedMessage.trim();
    if (!text) return;
    try {
      await copyTextToClipboard(text);
      setMessageCopied(true);
      showToast('Message copied. Paste it into your messaging app to send.', 'success');
      setTimeout(() => setMessageCopied(false), 2500);
    } catch {
      showToast('Could not copy automatically. You can select and copy the text above.', 'info');
    }
  };

  const handleQuickAddContact = async (e) => {
    e.preventDefault();
    setContactFormError('');

    const cleanedDigits = contactForm.mobile_number.replace(/[\s\-()]+/g, '');
    if (!/^\d{7,15}$/.test(cleanedDigits)) {
      setContactFormError('Please enter a valid mobile number (7 to 15 digits).');
      return;
    }
    if (!contactForm.authorization_confirmed) {
      setContactFormError('Please confirm authorization before saving this contact.');
      return;
    }

    setSavingContact(true);
    try {
      const created = await emergencyContactService.create({
        full_name: contactForm.full_name.trim(),
        relationship: contactForm.relationship.trim(),
        country_code: contactForm.country_code.trim(),
        mobile_number: cleanedDigits,
        authorization_confirmed: true,
        is_primary: contacts.length === 0,
      });
      setShowAddContactForm(false);
      setContactForm({
        full_name: '',
        relationship: 'Parent',
        country_code: '+91',
        mobile_number: '',
        authorization_confirmed: false,
      });
      setSelectedContactId(created.id);
      if (onContactsUpdated) {
        await onContactsUpdated();
      }
      showToast('Emergency contact saved privately for your use.', 'success');
    } catch (err) {
      setContactFormError(getErrorMessage(err, 'Could not save emergency contact.'));
    } finally {
      setSavingContact(false);
    }
  };

  // Compact view for earlier safety messages in the same thread
  if (!isLatestSafety) {
    return (
      <div
        role="region"
        aria-label="Safety support message"
        className="rounded-2xl border border-rose-200 bg-rose-50/75 p-4 text-[#222629] space-y-2.5"
      >
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2 text-xs font-semibold text-rose-800">
            <ShieldAlert className="h-4 w-4 text-rose-700" />
            <span>Safety-Focused Support</span>
          </div>
          <div className="flex items-center gap-2">
            <a
              href="tel:14416"
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white border border-rose-200 text-xs font-semibold text-rose-800 hover:bg-rose-100"
            >
              <PhoneCall className="h-3 w-3" />
              <span>Tele-MANAS: 14416</span>
            </a>
            <a
              href="tel:112"
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white border border-rose-200 text-xs font-semibold text-rose-800 hover:bg-rose-100"
            >
              <PhoneCall className="h-3 w-3" />
              <span>Emergency: 112</span>
            </a>
          </div>
        </div>
        <p className="text-sm leading-relaxed text-[#222629]">
          {renderFormattedText(message?.content)}
        </p>
      </div>
    );
  }

  return (
    <div
      role="alert"
      aria-label="Crisis support panel"
      className={`rounded-2xl border-2 p-5 shadow-sm space-y-5 ${
        isImmediateDanger
          ? 'border-rose-500 bg-rose-50 text-[#222629]'
          : 'border-rose-300 bg-rose-50/90 text-[#222629]'
      }`}
    >
      {/* 1. Supportive Crisis Response Header & Template Message */}
      <div className="flex items-start gap-3">
        <div
          className={`h-10 w-10 rounded-xl flex items-center justify-center shrink-0 ${
            isImmediateDanger ? 'bg-rose-600 text-white' : 'bg-rose-100 text-rose-700'
          }`}
        >
          {isImmediateDanger ? (
            <AlertOctagon className="h-5 w-5" />
          ) : (
            <ShieldAlert className="h-5 w-5" />
          )}
        </div>
        <div className="flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-base font-semibold text-rose-950">
              {isImmediateDanger
                ? 'Immediate Emergency Support'
                : 'Safety-Focused Support Active'}
            </h3>
            <Badge tone="rose">
              {meta.is_followup ? 'Safety Mode Active' : 'Crisis Support'}
            </Badge>
          </div>
          <div className="text-sm leading-relaxed text-rose-950/90">
            {renderFormattedText(message?.content)}
          </div>
        </div>
      </div>

      {/* Prominent Immediate Danger Banner when selected */}
      {isImmediateDanger && (
        <div className="rounded-xl border-2 border-rose-500 bg-white p-4 space-y-2 shadow-sm">
          <div className="flex items-center gap-2 text-sm font-bold text-rose-800">
            <AlertOctagon className="h-4.5 w-4.5 text-rose-600 shrink-0" />
            <span>Immediate Emergency Instructions (India)</span>
          </div>
          <p className="text-xs sm:text-sm text-[#222629] leading-relaxed">
            If you may be in immediate danger, please <strong>call 112 right now</strong> or go to
            the nearest hospital emergency department, and reach out to a trusted person immediately
            so you are not alone.
          </p>
          <div className="flex flex-wrap gap-2 pt-1">
            <a
              href="tel:112"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold transition-colors"
            >
              <PhoneCall className="h-3.5 w-3.5" />
              <span>Call 112 (Emergency Services)</span>
            </a>
            <a
              href="tel:14416"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#65558F] hover:bg-[#55477B] text-white text-xs font-semibold transition-colors"
            >
              <PhoneCall className="h-3.5 w-3.5" />
              <span>Call Tele-MANAS (14416)</span>
            </a>
          </div>
        </div>
      )}

      {/* 2. Emergency and Helpline Information (Always Visible Before & After Check-in) */}
      <div className="space-y-2.5">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-rose-900">
            Emergency &amp; Mental Health Helplines (India)
          </h4>
          <span className="text-[11px] text-rose-800">
            Available 24/7 · Free &amp; confidential
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {resources.map((res) => {
            const isPrimaryIndia = res.contact === '14416' || res.contact === '112';
            const emphasize112 = isImmediateDanger && res.contact === '112';
            return (
              <div
                key={res.contact}
                className={`rounded-xl bg-white p-3.5 flex flex-col justify-between border ${
                  emphasize112
                    ? 'border-2 border-rose-500 ring-2 ring-rose-200'
                    : isPrimaryIndia
                    ? 'border-rose-300'
                    : 'border-[#E5E1D8]'
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-rose-700 uppercase tracking-wide">
                      <PhoneCall className="h-3.5 w-3.5" />
                      <span>{res.contact === '112' ? 'Emergency' : 'Helpline'}</span>
                    </div>
                    <span className="text-sm font-bold text-[#222629]">{res.contact}</span>
                  </div>
                  <p className="mt-1 text-sm font-semibold text-[#222629]">{res.name}</p>
                  <p className="mt-0.5 text-xs text-[#5A626A] leading-snug">{res.description}</p>
                </div>

                <div className="mt-3 flex items-center justify-between gap-2 pt-2 border-t border-[#E5E1D8]/70">
                  <a
                    href={`tel:${res.contact}`}
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                      emphasize112
                        ? 'bg-rose-600 hover:bg-rose-700 text-white'
                        : 'bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-200'
                    }`}
                  >
                    <PhoneCall className="h-3.5 w-3.5" />
                    <span>Call {res.contact}</span>
                  </a>
                  <button
                    type="button"
                    onClick={() => handleCopyNumber(res.contact)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[#E5E1D8] bg-[#FAF9F6] hover:bg-white text-xs font-medium text-[#222629] cursor-pointer"
                    aria-label={`Copy ${res.contact}`}
                  >
                    {copiedNumber === res.contact ? (
                      <>
                        <Check className="h-3.5 w-3.5 text-[#446554]" />
                        <span>Copied</span>
                      </>
                    ) : (
                      <>
                        <Copy className="h-3.5 w-3.5 text-[#5A626A]" />
                        <span>Copy</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 3. Immediate Safety Check-in */}
      <div className="rounded-xl bg-white border border-[#E5E1D8] p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-[#65558F]">
              Immediate Safety Check-in
            </p>
            <h4 className="text-sm sm:text-base font-semibold text-[#222629] mt-0.5">
              {checkinQuestion}
            </h4>
          </div>
          {checkinStatus && (
            <Badge
              tone={
                checkinStatus === 'immediate_danger'
                  ? 'rose'
                  : checkinStatus === 'unsure'
                  ? 'amber'
                  : 'sage'
              }
            >
              {meta.checkin_status_label || 'Check-in recorded'}
            </Badge>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
          {checkinOptions.map((opt) => {
            const selected = checkinStatus === opt.id;
            const dangerStyle =
              opt.id === 'immediate_danger'
                ? selected
                  ? 'bg-rose-600 text-white border-rose-600 ring-2 ring-rose-200'
                  : 'bg-rose-50/70 hover:bg-rose-100 text-rose-900 border-rose-200'
                : opt.id === 'unsure'
                ? selected
                  ? 'bg-amber-600 text-white border-amber-600 ring-2 ring-amber-200'
                  : 'bg-amber-50/60 hover:bg-amber-100/80 text-amber-950 border-amber-200'
                : selected
                ? 'bg-[#446554] text-white border-[#446554] ring-2 ring-[#C3D8CB]'
                : 'bg-[#F0F5F2]/80 hover:bg-[#DFEAE3] text-[#223B2E] border-[#C3D8CB]';

            return (
              <button
                key={opt.id}
                type="button"
                disabled={submittingCheckin}
                onClick={() => handleSelectCheckin(opt.id)}
                aria-pressed={selected}
                className={`px-3.5 py-2.5 rounded-xl border text-xs sm:text-sm font-medium text-left transition-all cursor-pointer flex items-center justify-between gap-2 disabled:opacity-60 ${dangerStyle}`}
              >
                <span>{opt.label}</span>
                {selected && <CheckCircle2 className="h-4 w-4 shrink-0" />}
              </button>
            );
          })}
        </div>

        {checkinGuidance && (
          <div
            className={`rounded-xl p-3.5 border text-xs sm:text-sm leading-relaxed ${
              isImmediateDanger
                ? 'bg-rose-50 border-rose-300 text-rose-950'
                : checkinStatus === 'unsure'
                ? 'bg-amber-50/80 border-amber-200 text-amber-950'
                : 'bg-[#F0F5F2] border-[#C3D8CB] text-[#223B2E]'
            }`}
          >
            <p className="whitespace-pre-line">{checkinGuidance}</p>
          </div>
        )}

        <p className="text-[11px] text-[#5A626A]">
          Your check-in helps tailor immediate guidance. Safety-focused support and crisis
          helplines stay active regardless of your selection.
        </p>
      </div>

      {/* 4. Trusted Contact Assistance */}
      <div className="rounded-xl bg-white border border-[#E5E1D8] p-4 space-y-3.5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-[#65558F]">
              Trusted Contact Assistance
            </p>
            <h4 className="text-sm font-semibold text-[#222629] mt-0.5">
              Reach out to someone you trust (only when you choose)
            </h4>
          </div>
          <div className="inline-flex items-center gap-1 text-[11px] text-[#5A626A] bg-[#FAF9F6] border border-[#E5E1D8] px-2.5 py-1 rounded-full">
            <Lock className="h-3 w-3 text-[#65558F]" />
            <span>Private · Never automatic</span>
          </div>
        </div>

        {contactsLoading ? (
          <p className="text-xs text-[#5A626A]">Loading your saved emergency contacts...</p>
        ) : selectedContact ? (
          <div className="space-y-3">
            {/* Contact summary + switcher if multiple */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-[#222629]">
                    {selectedContact.full_name}
                  </span>
                  <Badge tone="lavender">{selectedContact.relationship}</Badge>
                  {selectedContact.is_primary && <Badge tone="sage">Primary</Badge>}
                </div>
                <p className="text-xs text-[#5A626A] mt-0.5">
                  {selectedContact.country_code} {selectedContact.mobile_number}
                  {selectedContact.alt_dial_number
                    ? ` · Alt: ${selectedContact.alt_country_code} ${selectedContact.alt_mobile_number}`
                    : ''}
                </p>
              </div>

              {contacts.length > 1 && (
                <select
                  aria-label="Choose saved emergency contact"
                  value={selectedContact.id}
                  onChange={(e) => {
                    setSelectedContactId(Number(e.target.value));
                    setConfirmCallPending(false);
                    setConfirmSmsPending(false);
                  }}
                  className="rounded-xl border border-[#E5E1D8] bg-white px-3 py-1.5 text-xs text-[#222629]"
                >
                  {contacts.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name} ({c.relationship})
                    </option>
                  ))}
                </select>
              )}
            </div>

            {/* Action Buttons */}
            <div className="flex flex-wrap gap-2.5">
              <Button
                size="sm"
                variant="sage"
                onClick={() => {
                  setConfirmCallPending((v) => !v);
                  setConfirmSmsPending(false);
                }}
              >
                <PhoneCall className="h-3.5 w-3.5" />
                <span>Contact Emergency Person</span>
              </Button>

              <Button
                size="sm"
                variant="secondary"
                onClick={() => setShowMessageComposer((v) => !v)}
              >
                <MessageSquare className="h-3.5 w-3.5" />
                <span>Prepare a Message to Share</span>
              </Button>

              <Button size="sm" variant="outline" onClick={handleCopyPreparedMessage}>
                {messageCopied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-[#446554]" />
                    <span>Message Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy Message</span>
                  </>
                )}
              </Button>
            </div>

            {/* Explicit Call Confirmation Step */}
            {confirmCallPending && (
              <div className="rounded-xl border border-[#C3D8CB] bg-[#F0F5F2]/80 p-3.5 space-y-2.5">
                <p className="text-xs text-[#222629] leading-relaxed">
                  Confirm calling <strong>{selectedContact.full_name}</strong> (
                  {selectedContact.dial_number}). This opens your device phone dialer. MindCare AI
                  never places calls automatically and cannot confirm whether the call connects.
                </p>
                <div className="flex flex-wrap items-center gap-2">
                  <a
                    href={`tel:${selectedContact.dial_number}`}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#446554] hover:bg-[#375345] text-white text-xs font-semibold transition-colors"
                  >
                    <PhoneCall className="h-3.5 w-3.5" />
                    <span>Confirm &amp; Call {selectedContact.full_name}</span>
                  </a>
                  {selectedContact.alt_dial_number && (
                    <a
                      href={`tel:${selectedContact.alt_dial_number}`}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white hover:bg-[#FAF9F6] text-[#375345] border border-[#C3D8CB] text-xs font-semibold transition-colors"
                    >
                      <PhoneCall className="h-3.5 w-3.5" />
                      <span>Confirm &amp; Call Alt</span>
                    </a>
                  )}
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setConfirmCallPending(false)}
                  >
                    Cancel
                  </Button>
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="space-y-3">
            <div className="rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="space-y-0.5">
                <p className="text-xs font-semibold text-[#222629]">
                  No emergency contact saved yet
                </p>
                <p className="text-xs text-[#5A626A]">
                  You can still copy a message to share with someone you trust, use the helplines
                  above, or add a private contact now.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setShowAddContactForm((v) => !v)}
                >
                  <UserPlus className="h-3.5 w-3.5" />
                  <span>{showAddContactForm ? 'Close Form' : 'Add Emergency Contact'}</span>
                </Button>
                <Link
                  to="/profile?tab=emergency"
                  className="text-xs font-medium text-[#65558F] hover:underline px-1"
                >
                  Open Profile
                </Link>
              </div>
            </div>

            <div className="flex flex-wrap gap-2.5">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => setShowMessageComposer((v) => !v)}
              >
                <MessageSquare className="h-3.5 w-3.5" />
                <span>Prepare a Message to Share</span>
              </Button>
              <Button size="sm" variant="outline" onClick={handleCopyPreparedMessage}>
                {messageCopied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-[#446554]" />
                    <span>Message Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy Message</span>
                  </>
                )}
              </Button>
            </div>

            {/* Inline Quick-Add Emergency Contact Form */}
            {showAddContactForm && (
              <form
                onSubmit={handleQuickAddContact}
                className="rounded-xl border border-[#D7CCE9] bg-[#F5F3FC]/40 p-3.5 space-y-3"
              >
                <p className="text-xs font-semibold text-[#222629]">
                  Add Private Emergency / Trusted Contact
                </p>
                {contactFormError && (
                  <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-800">
                    {contactFormError}
                  </div>
                )}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <input
                    type="text"
                    required
                    value={contactForm.full_name}
                    onChange={(e) =>
                      setContactForm((p) => ({ ...p, full_name: e.target.value }))
                    }
                    placeholder="Trusted person's full name *"
                    className="rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                  />
                  <select
                    value={contactForm.relationship}
                    onChange={(e) =>
                      setContactForm((p) => ({ ...p, relationship: e.target.value }))
                    }
                    className="rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                  >
                    {RELATIONSHIP_OPTIONS.map((rel) => (
                      <option key={rel} value={rel}>
                        {rel}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                  <select
                    value={contactForm.country_code}
                    onChange={(e) =>
                      setContactForm((p) => ({ ...p, country_code: e.target.value }))
                    }
                    className="rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                  >
                    {COUNTRY_CODES.map((c) => (
                      <option key={c.code} value={c.code}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                  <input
                    type="tel"
                    required
                    value={contactForm.mobile_number}
                    onChange={(e) =>
                      setContactForm((p) => ({ ...p, mobile_number: e.target.value }))
                    }
                    placeholder="Mobile number (7–15 digits) *"
                    className="sm:col-span-2 rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                  />
                </div>
                <label className="flex items-start gap-2 text-[11px] text-[#222629] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={contactForm.authorization_confirmed}
                    onChange={(e) =>
                      setContactForm((p) => ({
                        ...p,
                        authorization_confirmed: e.target.checked,
                      }))
                    }
                    className="mt-0.5 rounded border-[#D7CCE9] text-[#65558F]"
                  />
                  <span>
                    I confirm I am authorized to save this person&apos;s contact details for my
                    personal emergency reference.
                  </span>
                </label>
                <div className="flex flex-wrap gap-2">
                  <Button type="submit" size="sm" disabled={savingContact}>
                    <Plus className="h-3.5 w-3.5" />
                    <span>{savingContact ? 'Saving...' : 'Save Contact'}</span>
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setShowAddContactForm(false)}
                  >
                    Cancel
                  </Button>
                </div>
              </form>
            )}
          </div>
        )}

        {/* Prepared Message Editor & User-Confirmed Sharing */}
        {showMessageComposer && (
          <div className="rounded-xl border border-[#D7CCE9] bg-[#F5F3FC]/40 p-3.5 space-y-2.5">
            <label className="block text-xs font-semibold text-[#222629]">
              Review or edit message before sharing:
            </label>
            <textarea
              rows={3}
              value={preparedMessage}
              onChange={(e) => {
                setPreparedMessage(e.target.value);
                setMessageCopied(false);
              }}
              className="w-full rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs sm:text-sm text-[#222629] focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40"
            />
            <div className="flex flex-wrap items-center gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={handleCopyPreparedMessage}
                disabled={!preparedMessage.trim()}
              >
                {messageCopied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-[#446554]" />
                    <span>Copied to Clipboard</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy Message</span>
                  </>
                )}
              </Button>

              {selectedContact && (
                <Button
                  size="sm"
                  variant="primary"
                  disabled={!preparedMessage.trim()}
                  onClick={() => {
                    setConfirmSmsPending((v) => !v);
                    setConfirmCallPending(false);
                  }}
                >
                  <Send className="h-3.5 w-3.5" />
                  <span>Send via SMS App</span>
                </Button>
              )}
            </div>

            {confirmSmsPending && selectedContact && (
              <div className="rounded-xl border border-[#D7CCE9] bg-white p-3 space-y-2">
                <p className="text-xs text-[#222629]">
                  Open your device messaging app to prepare an SMS to{' '}
                  <strong>{selectedContact.full_name}</strong> ({selectedContact.dial_number})? You
                  will review and send it directly in your messaging app. MindCare AI does not send
                  messages automatically and cannot confirm delivery.
                </p>
                <div className="flex flex-wrap gap-2">
                  <a
                    href={`sms:${selectedContact.dial_number}?body=${encodeURIComponent(
                      preparedMessage.trim()
                    )}`}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#65558F] hover:bg-[#55477B] text-white text-xs font-semibold transition-colors"
                  >
                    <Send className="h-3.5 w-3.5" />
                    <span>Confirm &amp; Open SMS App</span>
                  </a>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setConfirmSmsPending(false)}
                  >
                    Cancel
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}

        <p className="text-[11px] text-[#5A626A] flex items-start gap-1.5">
          <HeartHandshake className="h-3.5 w-3.5 text-[#65558F] shrink-0 mt-0.5" />
          <span>
            Your emergency contacts stay private from therapists and the AI model. Nothing is sent or
            dialed unless you explicitly confirm and initiate it.
          </span>
        </p>
      </div>
    </div>
  );
}
