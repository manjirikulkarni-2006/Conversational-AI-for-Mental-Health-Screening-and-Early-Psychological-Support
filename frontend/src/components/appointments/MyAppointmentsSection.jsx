import React, { useState } from 'react';
import {
  Calendar,
  CalendarCheck,
  Clock,
  RefreshCw,
  Stethoscope,
  XCircle,
} from 'lucide-react';
import { Badge, Button, Card, EmptyState } from '../common/UI';
import { formatDateTime } from '../../utils/dateTime';
import { formatSlotDate, formatTime12h, SESSION_MODE_META } from './appointmentUtils';

function AppointmentStatusBadge({ status, isUpcoming }) {
  if (status === 'completed') {
    return <Badge tone="sage">Completed</Badge>;
  }
  if (status === 'cancelled') {
    return <Badge tone="rose">Cancelled</Badge>;
  }
  if (isUpcoming) {
    return <Badge tone="lavender">Confirmed</Badge>;
  }
  return <Badge tone="neutral">Past Session</Badge>;
}

export function MyAppointmentsSection({
  appointmentsData,
  onCancelAppointment,
  onOpenReschedule,
  onGoToBook,
}) {
  const [cancellingId, setCancellingId] = useState(null);
  const [cancelReason, setCancelReason] = useState('');
  const [submittingCancel, setSubmittingCancel] = useState(false);

  const upcoming = appointmentsData?.upcoming || [];
  const previous = appointmentsData?.previous || [];

  const handleConfirmCancel = async (appointmentId) => {
    setSubmittingCancel(true);
    try {
      await onCancelAppointment(appointmentId, cancelReason);
      setCancellingId(null);
      setCancelReason('');
    } finally {
      setSubmittingCancel(false);
    }
  };

  const renderCard = (appt, allowActions) => {
    const modeMeta = SESSION_MODE_META[appt.session_mode] || SESSION_MODE_META.video;
    const ModeIcon = modeMeta.icon;
    const isCancellingThis = cancellingId === appt.id;

    return (
      <Card key={appt.id} className="space-y-3" padding="p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <AppointmentStatusBadge status={appt.status} isUpcoming={appt.is_upcoming} />
              <span className="text-[11px] font-mono text-[#5A626A] bg-[#FAF9F6] px-2 py-0.5 rounded-lg border border-[#E5E1D8]">
                {appt.booking_reference}
              </span>
            </div>
            <h4 className="text-base font-semibold text-[#222629] flex items-center gap-1.5">
              <Stethoscope className="h-4 w-4 text-[#65558F] shrink-0" />
              <span>{appt.therapist_name}</span>
            </h4>
            {appt.therapist_qualifications && (
              <p className="text-xs text-[#65558F] font-medium">{appt.therapist_qualifications}</p>
            )}
          </div>

          <div className="text-left sm:text-right space-y-1">
            <p className="text-sm font-semibold text-[#222629] flex sm:justify-end items-center gap-1.5">
              <Calendar className="h-4 w-4 text-[#446554]" />
              <span>{formatSlotDate(appt.appointment_date)}</span>
            </p>
            <p className="text-xs text-[#5A626A] flex sm:justify-end items-center gap-1.5">
              <Clock className="h-3.5 w-3.5" />
              <span>
                {formatTime12h(appt.start_time)} – {formatTime12h(appt.end_time)}
              </span>
            </p>
            <div className="flex sm:justify-end">
              <Badge tone="neutral">
                <ModeIcon className="h-3 w-3" />
                <span>{modeMeta.label}</span>
              </Badge>
            </div>
          </div>
        </div>

        {appt.reason && (
          <p className="text-xs text-[#5A626A] bg-[#FAF9F6] px-3 py-2 rounded-xl border border-[#E5E1D8]">
            <strong className="text-[#222629]">Session note:</strong> {appt.reason}
          </p>
        )}

        {appt.status === 'cancelled' && (
          <div className="text-xs text-rose-800 bg-rose-50/70 px-3 py-2 rounded-xl border border-rose-200 space-y-0.5">
            <p>
              Cancelled by {appt.cancelled_by_role === 'therapist' ? 'therapist' : 'you'}
              {appt.cancelled_at ? ` on ${formatDateTime(appt.cancelled_at)}` : ''}.
            </p>
            {appt.cancellation_reason && (
              <p>
                <strong>Reason:</strong> {appt.cancellation_reason}
              </p>
            )}
          </div>
        )}

        {allowActions && appt.is_upcoming && (
          <div className="pt-2 border-t border-[#E5E1D8] space-y-3">
            {isCancellingThis ? (
              <div className="p-3 rounded-xl bg-rose-50/60 border border-rose-200 space-y-2.5">
                <p className="text-xs font-semibold text-rose-900">
                  Cancel this appointment? The time slot will be released for others.
                </p>
                <input
                  type="text"
                  value={cancelReason}
                  onChange={(e) => setCancelReason(e.target.value)}
                  placeholder="Optional cancellation reason"
                  maxLength={300}
                  className="w-full rounded-xl border border-rose-200 bg-white px-3 py-2 text-xs"
                />
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="danger"
                    disabled={submittingCancel}
                    onClick={() => handleConfirmCancel(appt.id)}
                  >
                    <XCircle className="h-3.5 w-3.5" />
                    <span>{submittingCancel ? 'Cancelling...' : 'Confirm Cancellation'}</span>
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={submittingCancel}
                    onClick={() => {
                      setCancellingId(null);
                      setCancelReason('');
                    }}
                  >
                    Keep Appointment
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] text-[#5A626A]">
                  Booked {formatDateTime(appt.booked_at)}
                </span>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => onOpenReschedule(appt)}
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    <span>Reschedule</span>
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    className="text-rose-700 border-rose-200 hover:bg-rose-50"
                    onClick={() => {
                      setCancellingId(appt.id);
                      setCancelReason('');
                    }}
                  >
                    <XCircle className="h-3.5 w-3.5" />
                    <span>Cancel</span>
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </Card>
    );
  };

  return (
    <div className="space-y-8">
      {/* Upcoming Appointments */}
      <div className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h3 className="text-lg font-semibold text-[#222629]">Upcoming Appointments</h3>
            <p className="text-xs text-[#5A626A]">
              Scheduled sessions you can reschedule or cancel anytime beforehand.
            </p>
          </div>
          <Badge tone="lavender">{upcoming.length} upcoming</Badge>
        </div>

        {upcoming.length === 0 ? (
          <EmptyState
            icon={CalendarCheck}
            title="No upcoming appointments"
            description="Browse available therapists and reserve a date and time slot that works for you."
            action={
              onGoToBook && (
                <Button size="sm" onClick={onGoToBook}>
                  Book an Appointment
                </Button>
              )
            }
          />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {upcoming.map((appt) => renderCard(appt, true))}
          </div>
        )}
      </div>

      {/* Previous Appointments */}
      <div className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-semibold text-[#222629]">Previous Appointments</h3>
            <p className="text-xs text-[#5A626A]">
              Completed, past, and cancelled appointment history.
            </p>
          </div>
          <Badge tone="neutral">{previous.length} past</Badge>
        </div>

        {previous.length === 0 ? (
          <Card className="bg-[#FAF9F6] border-dashed border-[#D7CCE9]" padding="p-6">
            <p className="text-xs text-[#5A626A] text-center">
              You have no previous or cancelled appointments yet.
            </p>
          </Card>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {previous.map((appt) => renderCard(appt, false))}
          </div>
        )}
      </div>
    </div>
  );
}
