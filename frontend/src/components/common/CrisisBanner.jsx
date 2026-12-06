import React, { useState } from 'react';
import { Check, Copy, PhoneCall, ShieldAlert, HeartHandshake } from 'lucide-react';

const DEFAULT_RESOURCES = [
  {
    name: 'Tele-MANAS (Government of India)',
    contact: '14416',
    description: '24/7 toll-free national mental health support helpline (also 1800-891-4416).',
  },
  {
    name: 'National Emergency Services',
    contact: '112',
    description: 'Immediate emergency response for urgent or life-threatening situations.',
  },
  {
    name: 'KIRAN Mental Health Helpline',
    contact: '1800-599-0019',
    description: '24/7 toll-free mental health support helpline across India.',
  },
];

export function CrisisBanner({
  title = 'Immediate Support & Crisis Resources',
  message,
  resources = DEFAULT_RESOURCES,
}) {
  const [copiedContact, setCopiedContact] = useState(null);
  const list = resources && resources.length > 0 ? resources : DEFAULT_RESOURCES;

  const handleCopy = async (contact) => {
    try {
      await navigator.clipboard.writeText(contact);
      setCopiedContact(contact);
      setTimeout(() => setCopiedContact((prev) => (prev === contact ? null : prev)), 2000);
    } catch {
      // Clipboard API may be unavailable in restricted contexts
    }
  };

  return (
    <div
      role="alert"
      className="rounded-2xl border-2 border-rose-300 bg-rose-50/95 p-5 text-rose-950 shadow-sm"
    >
      <div className="flex items-start gap-3">
        <div className="h-10 w-10 rounded-xl bg-rose-100 text-rose-700 flex items-center justify-center shrink-0">
          <ShieldAlert className="h-5 w-5" />
        </div>
        <div className="flex-1 space-y-3">
          <div>
            <h3 className="text-base font-semibold text-rose-950">{title}</h3>
            {message && (
              <p className="mt-1 text-sm leading-relaxed text-rose-900 whitespace-pre-line">
                {message}
              </p>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {list.map((res) => (
              <div
                key={res.contact}
                className="rounded-xl bg-white border border-rose-200 p-3.5 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-rose-700 uppercase tracking-wide">
                    <PhoneCall className="h-3.5 w-3.5" />
                    <span>Helpline</span>
                  </div>
                  <p className="mt-1 text-sm font-semibold text-[#222629]">{res.name}</p>
                  <p className="mt-0.5 text-xs text-[#5A626A] leading-snug">{res.description}</p>
                </div>
                <div className="mt-2.5 flex items-center justify-between gap-2">
                  <a
                    href={`tel:${res.contact}`}
                    className="inline-flex items-center gap-1.5 text-sm font-bold text-rose-700 hover:text-rose-800"
                  >
                    <span>Call {res.contact}</span>
                  </a>
                  <button
                    type="button"
                    onClick={() => handleCopy(res.contact)}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded-lg border border-rose-200 bg-rose-50/70 hover:bg-rose-100 text-[11px] font-medium text-rose-800 cursor-pointer"
                    aria-label={`Copy ${res.contact}`}
                  >
                    {copiedContact === res.contact ? (
                      <>
                        <Check className="h-3 w-3" />
                        <span>Copied</span>
                      </>
                    ) : (
                      <>
                        <Copy className="h-3 w-3" />
                        <span>Copy</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="flex items-center gap-2 text-xs text-rose-900/90 pt-1">
            <HeartHandshake className="h-4 w-4 shrink-0 text-rose-700" />
            <span>
              MindCare AI is not an emergency or medical diagnostic service. Reaching out to a trained
              counselor, doctor, or trusted loved one right now is the safest step.
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
