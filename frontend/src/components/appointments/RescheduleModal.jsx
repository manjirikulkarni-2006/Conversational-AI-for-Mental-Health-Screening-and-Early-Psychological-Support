import React, { useEffect, useState } from 'react';
import { Calendar, Clock, RefreshCw, X } from 'lucide-react';
import { Badge, Button, EmptyState, LoadingSpinner } from '../common/UI';
import { appointmentService } from '../../services/appointmentService';
import { getErrorMessage } from '../../services/api';
import { formatSlotDate, formatTime12h, SESSION_MODE_META } from './appointmentUtils';

export function RescheduleModal({ appointment, onClose, onRescheduled }) {
  const [availableDates, setAvailableDates] = useState([]);
  const [slots, setSlots] = useState([]);
  const [selectedDate, setSelectedDate] = useState('');
  const [selectedSlotId, setSelectedSlotId] = useState(null);
  const [reason, setReason] = useState(appointment?.reason || '');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!appointment) return;
    let active = true;
    const loadSlots = async () => {
      setLoading(true);
      setError('');
      try {
        const res = await appointmentService.getTherapistSlots(appointment.therapist_id);
        if (!active) return;
        const dates = res.available_dates || [];
        setAvailableDates(dates);
        setSlots(res.slots || []);
        if (dates.length > 0) {
          setSelectedDate(dates[0].slot_date);
        }
      } catch (err) {
        if (active) {
          setError(getErrorMessage(err, 'Could not load available slots for rescheduling.'));
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    loadSlots();
    return () => {
      active = false;
    };
  }, [appointment]);

  if (!appointment) return null;

  const visibleSlots = selectedDate
    ? slots.filter((s) => s.slot_date === selectedDate)
    : slots;

  const handleConfirm = async () => {
    if (!selectedSlotId) return;
    setSubmitting(true);
    setError('');
    try {
      const confirmation = await appointmentService.rescheduleAppointment(appointment.id, {
        new_slot_id: selectedSlotId,
        reason,
      });
      onRescheduled(confirmation);
    } catch (err) {
      setError(getErrorMessage(err, 'Could not reschedule appointment.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-[1px]">
      <div className="w-full max-w-xl bg-white rounded-2xl border border-[#E5E1D8] shadow-xl overflow-hidden max-h-[90vh] flex flex-col">
        <div className="px-5 py-4 border-b border-[#E5E1D8] bg-[#F5F3FC]/70 flex items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-[#222629]">Reschedule Appointment</h3>
            <p className="text-xs text-[#5A626A]">
              {appointment.therapist_name} &bull; Current:{' '}
              {formatSlotDate(appointment.appointment_date)} at{' '}
              {formatTime12h(appointment.start_time)}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-[#5A626A] hover:bg-white cursor-pointer"
            aria-label="Close reschedule dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-5 space-y-4 overflow-y-auto">
          {error && (
            <div className="rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-xs text-rose-800">
              {error}
            </div>
          )}

          {loading ? (
            <LoadingSpinner label="Checking available slots..." />
          ) : availableDates.length === 0 ? (
            <EmptyState
              icon={Calendar}
              title="No alternative slots available"
              description={`${appointment.therapist_name} currently has no other open time slots. Please check back later or message your therapist.`}
            />
          ) : (
            <>
              <div>
                <p className="text-xs font-semibold text-[#222629] mb-2">1. Select New Date</p>
                <div className="flex flex-wrap gap-2">
                  {availableDates.map((d) => {
                    const active = d.slot_date === selectedDate;
                    return (
                      <button
                        key={d.slot_date}
                        type="button"
                        onClick={() => {
                          setSelectedDate(d.slot_date);
                          setSelectedSlotId(null);
                        }}
                        className={`px-3 py-2 rounded-xl border text-xs font-medium transition-colors cursor-pointer ${
                          active
                            ? 'bg-[#65558F] text-white border-[#65558F]'
                            : 'bg-[#FAF9F6] text-[#222629] border-[#E5E1D8] hover:border-[#65558F]/50'
                        }`}
                      >
                        <span>{formatSlotDate(d.slot_date)}</span>
                        <span
                          className={`ml-1.5 px-1.5 py-0.5 rounded-full text-[10px] ${
                            active ? 'bg-white/20 text-white' : 'bg-[#EAE4F7] text-[#55477B]'
                          }`}
                        >
                          {d.available_count}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <p className="text-xs font-semibold text-[#222629] mb-2">2. Select New Time Slot</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {visibleSlots.map((slot) => {
                    const selected = slot.id === selectedSlotId;
                    const modeMeta = SESSION_MODE_META[slot.session_mode] || SESSION_MODE_META.video;
                    const ModeIcon = modeMeta.icon;
                    return (
                      <button
                        key={slot.id}
                        type="button"
                        onClick={() => setSelectedSlotId(slot.id)}
                        className={`text-left p-3 rounded-xl border transition-all cursor-pointer ${
                          selected
                            ? 'bg-[#F5F3FC] border-[#65558F] ring-2 ring-[#65558F]/20'
                            : 'bg-[#FAF9F6] border-[#E5E1D8] hover:bg-white'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-[#222629] flex items-center gap-1.5">
                            <Clock className="h-3.5 w-3.5 text-[#65558F]" />
                            {formatTime12h(slot.start_time)} – {formatTime12h(slot.end_time)}
                          </span>
                          <Badge tone={selected ? 'lavender' : 'neutral'}>
                            <ModeIcon className="h-3 w-3" />
                            <span>{modeMeta.shortLabel}</span>
                          </Badge>
                        </div>
                        {slot.notes && (
                          <p className="text-[11px] text-[#5A626A] mt-1">{slot.notes}</p>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#222629] mb-1">
                  Session Note / Reason (Optional)
                </label>
                <textarea
                  rows={2}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  maxLength={500}
                  placeholder="Optional note for your therapist"
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-xs focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40"
                />
              </div>
            </>
          )}
        </div>

        <div className="px-5 py-3.5 border-t border-[#E5E1D8] bg-[#FAF9F6] flex items-center justify-end gap-2">
          <Button variant="outline" size="sm" onClick={onClose} disabled={submitting}>
            Keep Current Time
          </Button>
          <Button
            size="sm"
            onClick={handleConfirm}
            disabled={submitting || !selectedSlotId || loading}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            <span>{submitting ? 'Rescheduling...' : 'Confirm Reschedule'}</span>
          </Button>
        </div>
      </div>
    </div>
  );
}
