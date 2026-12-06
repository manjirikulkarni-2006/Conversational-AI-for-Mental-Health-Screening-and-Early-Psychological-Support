import React from 'react';
import { Calendar, CheckCircle2, Clock, Stethoscope, X } from 'lucide-react';
import { Badge, Button, Card } from '../common/UI';
import { formatSlotDate, formatTime12h, SESSION_MODE_META } from './appointmentUtils';

export function BookingConfirmationCard({ confirmation, onViewMyAppointments, onDismiss }) {
  if (!confirmation?.appointment) return null;
  const appt = confirmation.appointment;
  const modeMeta = SESSION_MODE_META[appt.session_mode] || SESSION_MODE_META.video;
  const ModeIcon = modeMeta.icon;

  return (
    <Card className="bg-gradient-to-r from-[#F0F5F2] via-white to-[#F5F3FC] border-[#C3D8CB]">
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-3.5">
          <div className="h-11 w-11 rounded-2xl bg-[#446554] text-white flex items-center justify-center shrink-0 shadow-sm">
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="sage">Booking Confirmed</Badge>
              <Badge tone="lavender">Ref: {appt.booking_reference}</Badge>
            </div>
            <h3 className="text-lg font-bold text-[#222629]">{confirmation.message}</h3>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-1 text-xs text-[#222629]">
              <div className="flex items-center gap-2 bg-white/85 px-3 py-2 rounded-xl border border-[#E5E1D8]">
                <Stethoscope className="h-4 w-4 text-[#65558F] shrink-0" />
                <div className="min-w-0">
                  <p className="text-[11px] text-[#5A626A]">Therapist</p>
                  <p className="font-semibold truncate">{appt.therapist_name}</p>
                </div>
              </div>
              <div className="flex items-center gap-2 bg-white/85 px-3 py-2 rounded-xl border border-[#E5E1D8]">
                <Calendar className="h-4 w-4 text-[#446554] shrink-0" />
                <div>
                  <p className="text-[11px] text-[#5A626A]">Date</p>
                  <p className="font-semibold">{formatSlotDate(appt.appointment_date)}</p>
                </div>
              </div>
              <div className="flex items-center gap-2 bg-white/85 px-3 py-2 rounded-xl border border-[#E5E1D8]">
                <Clock className="h-4 w-4 text-[#65558F] shrink-0" />
                <div>
                  <p className="text-[11px] text-[#5A626A]">Time &amp; Mode</p>
                  <p className="font-semibold">
                    {formatTime12h(appt.start_time)} – {formatTime12h(appt.end_time)}
                  </p>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs text-[#5A626A]">
              <span className="inline-flex items-center gap-1 font-medium text-[#222629]">
                <ModeIcon className="h-3.5 w-3.5 text-[#446554]" />
                {modeMeta.label}
              </span>
              {appt.reason && (
                <span>
                  &bull; <strong>Note:</strong> {appt.reason}
                </span>
              )}
            </div>

            <div className="flex flex-wrap gap-2 pt-1">
              {onViewMyAppointments && (
                <Button size="sm" variant="sage" onClick={onViewMyAppointments}>
                  View My Appointments
                </Button>
              )}
              {onDismiss && (
                <Button size="sm" variant="outline" onClick={onDismiss}>
                  Book Another Slot
                </Button>
              )}
            </div>
          </div>
        </div>

        {onDismiss && (
          <button
            type="button"
            onClick={onDismiss}
            className="p-1.5 rounded-lg text-[#5A626A] hover:bg-white cursor-pointer"
            aria-label="Close confirmation"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>
    </Card>
  );
}
