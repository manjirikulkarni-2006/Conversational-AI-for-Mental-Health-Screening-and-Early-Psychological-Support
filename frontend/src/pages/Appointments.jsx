import React, { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Calendar,
  CalendarCheck,
  CheckCircle2,
  Clock,
  Search,
  ShieldCheck,
  Stethoscope,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { BookingConfirmationCard } from '../components/appointments/BookingConfirmationCard';
import { MyAppointmentsSection } from '../components/appointments/MyAppointmentsSection';
import { RescheduleModal } from '../components/appointments/RescheduleModal';
import {
  formatSlotDate,
  formatTime12h,
  SESSION_MODE_META,
} from '../components/appointments/appointmentUtils';
import { appointmentService } from '../services/appointmentService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';

function VerificationBadge({ status }) {
  if (status === 'verified') {
    return (
      <Badge tone="sage">
        <ShieldCheck className="h-3 w-3" />
        <span>Verified</span>
      </Badge>
    );
  }
  if (status === 'rejected') {
    return <Badge tone="rose">Verification Declined</Badge>;
  }
  return (
    <Badge tone="amber">
      <Clock className="h-3 w-3" />
      <span>Pending Verification</span>
    </Badge>
  );
}

export default function Appointments() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = searchParams.get('tab') === 'my' ? 'my' : 'book';
  const initialTherapistId = searchParams.get('therapist')
    ? Number(searchParams.get('therapist'))
    : null;

  const [activeTab, setActiveTab] = useState(initialTab);
  const [therapists, setTherapists] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedSpecialization, setSelectedSpecialization] = useState('');
  const [selectedTherapistId, setSelectedTherapistId] = useState(initialTherapistId);

  const [availability, setAvailability] = useState(null);
  const [selectedDate, setSelectedDate] = useState('');
  const [selectedSlotId, setSelectedSlotId] = useState(null);
  const [bookingReason, setBookingReason] = useState('');

  const [appointmentsData, setAppointmentsData] = useState({
    upcoming: [],
    previous: [],
    counts: { upcoming: 0, previous: 0, total: 0 },
  });

  const [confirmation, setConfirmation] = useState(null);
  const [rescheduleTarget, setRescheduleTarget] = useState(null);

  const [loadingPage, setLoadingPage] = useState(true);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [bookingSubmitting, setBookingSubmitting] = useState(false);
  const [error, setError] = useState('');

  const { showToast } = useToast();

  const loadInitialData = async () => {
    setLoadingPage(true);
    setError('');
    try {
      const [therapistList, myAppts] = await Promise.all([
        appointmentService.listTherapists(),
        appointmentService.getMyAppointments(),
      ]);
      setTherapists(therapistList || []);
      setAppointmentsData(
        myAppts || { upcoming: [], previous: [], counts: { upcoming: 0, previous: 0, total: 0 } }
      );

      if (therapistList?.length > 0) {
        const preferred =
          initialTherapistId &&
          therapistList.some((t) => t.therapist_id === initialTherapistId)
            ? initialTherapistId
            : therapistList[0].therapist_id;
        setSelectedTherapistId((prev) => prev || preferred);
      }
    } catch (err) {
      setError(getErrorMessage(err, 'Could not load therapists and appointments.'));
    } finally {
      setLoadingPage(false);
    }
  };

  useEffect(() => {
    loadInitialData();
  }, []);

  const loadTherapistAvailability = async (therapistId, { keepDate = false } = {}) => {
    if (!therapistId) {
      setAvailability(null);
      return;
    }
    setLoadingSlots(true);
    try {
      const res = await appointmentService.getTherapistSlots(therapistId);
      setAvailability(res);
      const dates = res.available_dates || [];
      setSelectedSlotId(null);
      if (dates.length === 0) {
        setSelectedDate('');
      } else if (keepDate && dates.some((d) => d.slot_date === selectedDate)) {
        // Keep current date selection if slots remain
      } else {
        setSelectedDate(dates[0].slot_date);
      }
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not load therapist time slots.'), 'error');
      setAvailability(null);
    } finally {
      setLoadingSlots(false);
    }
  };

  useEffect(() => {
    if (selectedTherapistId) {
      loadTherapistAvailability(selectedTherapistId);
    }
  }, [selectedTherapistId]);

  const allSpecializations = useMemo(() => {
    const set = new Set();
    therapists.forEach((t) => (t.specializations || []).forEach((s) => set.add(s)));
    return Array.from(set).sort();
  }, [therapists]);

  const filteredTherapists = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return therapists.filter((t) => {
      if (selectedSpecialization && !(t.specializations || []).includes(selectedSpecialization)) {
        return false;
      }
      if (!q) return true;
      const haystack = [
        t.full_name,
        t.qualifications,
        t.professional_description,
        ...(t.specializations || []),
      ]
        .join(' ')
        .toLowerCase();
      return haystack.includes(q);
    });
  }, [therapists, searchQuery, selectedSpecialization]);

  const selectedTherapist = useMemo(
    () => therapists.find((t) => t.therapist_id === selectedTherapistId) || availability?.therapist,
    [therapists, selectedTherapistId, availability]
  );

  const visibleSlots = useMemo(() => {
    const slots = availability?.slots || [];
    if (!selectedDate) return slots;
    return slots.filter((s) => s.slot_date === selectedDate);
  }, [availability, selectedDate]);

  const selectedSlot = useMemo(
    () => (availability?.slots || []).find((s) => s.id === selectedSlotId) || null,
    [availability, selectedSlotId]
  );

  const switchTab = (tab) => {
    setActiveTab(tab);
    const next = new URLSearchParams(searchParams);
    if (tab === 'my') next.set('tab', 'my');
    else next.delete('tab');
    setSearchParams(next, { replace: true });
  };

  const handleBook = async (e) => {
    e.preventDefault();
    if (!selectedSlotId || bookingSubmitting) return;
    setBookingSubmitting(true);
    try {
      const res = await appointmentService.bookAppointment({
        slot_id: selectedSlotId,
        reason: bookingReason,
      });
      setConfirmation(res);
      setBookingReason('');
      setSelectedSlotId(null);
      showToast('Appointment booked successfully!', 'success');

      const [therapistList, myAppts] = await Promise.all([
        appointmentService.listTherapists(),
        appointmentService.getMyAppointments(),
      ]);
      setTherapists(therapistList || []);
      setAppointmentsData(myAppts);
      await loadTherapistAvailability(selectedTherapistId, { keepDate: true });
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not complete appointment booking.'), 'error');
      await loadTherapistAvailability(selectedTherapistId, { keepDate: true });
    } finally {
      setBookingSubmitting(false);
    }
  };

  const handleCancelAppointment = async (appointmentId, cancellationReason) => {
    try {
      await appointmentService.cancelAppointment(appointmentId, cancellationReason);
      showToast('Appointment cancelled and slot released.', 'info');
      const [therapistList, myAppts] = await Promise.all([
        appointmentService.listTherapists(),
        appointmentService.getMyAppointments(),
      ]);
      setTherapists(therapistList || []);
      setAppointmentsData(myAppts);
      if (selectedTherapistId) {
        await loadTherapistAvailability(selectedTherapistId, { keepDate: true });
      }
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not cancel appointment.'), 'error');
      throw err;
    }
  };

  const handleRescheduled = async (rescheduleConfirmation) => {
    setRescheduleTarget(null);
    setConfirmation(rescheduleConfirmation);
    showToast('Appointment rescheduled successfully!', 'success');
    const [therapistList, myAppts] = await Promise.all([
      appointmentService.listTherapists(),
      appointmentService.getMyAppointments(),
    ]);
    setTherapists(therapistList || []);
    setAppointmentsData(myAppts);
    if (selectedTherapistId) {
      await loadTherapistAvailability(selectedTherapistId, { keepDate: true });
    }
  };

  return (
    <AppShell
      title="Appointments"
      description="Browse therapists, select an available date and time slot, and manage your booked sessions."
    >
      {loadingPage ? (
        <LoadingSpinner label="Loading appointment booking..." />
      ) : error ? (
        <Card className="border-rose-200 bg-rose-50/70">
          <p className="text-sm text-rose-800 mb-3">{error}</p>
          <Button variant="outline" size="sm" onClick={loadInitialData}>
            Retry
          </Button>
        </Card>
      ) : (
        <div className="space-y-6">
          {/* Tab Switcher */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="inline-flex p-1 rounded-2xl bg-white border border-[#E5E1D8] shadow-2xs">
              <button
                type="button"
                onClick={() => switchTab('book')}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium transition-colors cursor-pointer ${
                  activeTab === 'book'
                    ? 'bg-[#65558F] text-white shadow-xs'
                    : 'text-[#5A626A] hover:text-[#222629]'
                }`}
              >
                <Calendar className="h-4 w-4" />
                <span>Book Appointment</span>
              </button>
              <button
                type="button"
                onClick={() => switchTab('my')}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium transition-colors cursor-pointer ${
                  activeTab === 'my'
                    ? 'bg-[#65558F] text-white shadow-xs'
                    : 'text-[#5A626A] hover:text-[#222629]'
                }`}
              >
                <CalendarCheck className="h-4 w-4" />
                <span>My Appointments</span>
                {appointmentsData.counts?.upcoming > 0 && (
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                      activeTab === 'my'
                        ? 'bg-white text-[#65558F]'
                        : 'bg-[#F5F3FC] text-[#65558F]'
                    }`}
                  >
                    {appointmentsData.counts.upcoming}
                  </span>
                )}
              </button>
            </div>
          </div>

          {/* Booking / Reschedule Confirmation Banner */}
          {confirmation && (
            <BookingConfirmationCard
              confirmation={confirmation}
              onViewMyAppointments={
                activeTab !== 'my' ? () => switchTab('my') : undefined
              }
              onDismiss={() => setConfirmation(null)}
            />
          )}

          {activeTab === 'my' ? (
            <MyAppointmentsSection
              appointmentsData={appointmentsData}
              onCancelAppointment={handleCancelAppointment}
              onOpenReschedule={(appt) => setRescheduleTarget(appt)}
              onGoToBook={() => switchTab('book')}
            />
          ) : (
            <div className="space-y-6">
              {/* Step 1: Therapist Selection */}
              <Card className="space-y-4">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                  <div>
                    <Badge tone="lavender">Step 1 of 3</Badge>
                    <h2 className="text-lg font-semibold text-[#222629] mt-1">
                      Select an Available Therapist
                    </h2>
                    <p className="text-xs text-[#5A626A]">
                      Review specializations, qualifications, and real-time slot availability.
                    </p>
                  </div>

                  <div className="flex flex-col sm:flex-row gap-2 sm:items-center">
                    <div className="relative">
                      <Search className="h-4 w-4 text-[#5A626A] absolute left-3 top-1/2 -translate-y-1/2" />
                      <input
                        type="text"
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        placeholder="Search therapist or specialty..."
                        className="pl-9 pr-3 py-2 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-xs w-full sm:w-56 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40"
                      />
                    </div>
                    {allSpecializations.length > 0 && (
                      <select
                        value={selectedSpecialization}
                        onChange={(e) => setSelectedSpecialization(e.target.value)}
                        className="px-3 py-2 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-xs focus:bg-white focus:outline-none"
                      >
                        <option value="">All Specializations</option>
                        {allSpecializations.map((sp) => (
                          <option key={sp} value={sp}>
                            {sp}
                          </option>
                        ))}
                      </select>
                    )}
                  </div>
                </div>

                {filteredTherapists.length === 0 ? (
                  <EmptyState
                    icon={Stethoscope}
                    title="No matching therapists found"
                    description="Try clearing your search or specialization filter, or check back as therapists publish their profiles and slots."
                  />
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {filteredTherapists.map((t) => {
                      const isSelected = t.therapist_id === selectedTherapistId;
                      return (
                        <div
                          key={t.therapist_id}
                          onClick={() => setSelectedTherapistId(t.therapist_id)}
                          role="button"
                          tabIndex={0}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' || e.key === ' ') {
                              e.preventDefault();
                              setSelectedTherapistId(t.therapist_id);
                            }
                          }}
                          className={`p-4 rounded-2xl border transition-all cursor-pointer space-y-3 ${
                            isSelected
                              ? 'bg-[#F5F3FC]/70 border-[#65558F] ring-2 ring-[#65558F]/20'
                              : 'bg-[#FAF9F6] border-[#E5E1D8] hover:bg-white hover:border-[#D7CCE9]'
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h3 className="text-base font-semibold text-[#222629]">
                                {t.full_name}
                              </h3>
                              <p className="text-xs font-medium text-[#65558F]">
                                {t.qualifications || 'Registered Therapist'}
                              </p>
                            </div>
                            <VerificationBadge status={t.verification_status} />
                          </div>

                          {t.specializations?.length > 0 && (
                            <div className="flex flex-wrap gap-1.5">
                              {t.specializations.map((sp) => (
                                <Badge key={sp} tone="lavender">
                                  {sp}
                                </Badge>
                              ))}
                            </div>
                          )}

                          {t.professional_description && (
                            <p className="text-xs text-[#5A626A] line-clamp-2 leading-relaxed">
                              {t.professional_description}
                            </p>
                          )}

                          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#E5E1D8]/80 text-xs">
                            <span
                              className={`font-semibold ${
                                t.upcoming_available_slots_count > 0
                                  ? 'text-[#446554]'
                                  : 'text-[#5A626A]'
                              }`}
                            >
                              {t.upcoming_available_slots_count > 0
                                ? `${t.upcoming_available_slots_count} open slot${
                                    t.upcoming_available_slots_count > 1 ? 's' : ''
                                  } (Next: ${formatSlotDate(t.next_available_date, {
                                    includeWeekday: false,
                                  })})`
                                : 'No open slots published yet'}
                            </span>
                            <span
                              className={`px-2.5 py-1 rounded-lg font-medium ${
                                isSelected
                                  ? 'bg-[#65558F] text-white'
                                  : 'bg-white border border-[#E5E1D8] text-[#222629]'
                              }`}
                            >
                              {isSelected ? 'Selected' : 'Select Therapist'}
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </Card>

              {/* Step 2 & Step 3: Date/Slot Picker + Booking Summary */}
              {selectedTherapist && (
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                  {/* Step 2: Date and Time Slots */}
                  <Card className="lg:col-span-7 space-y-5">
                    <div>
                      <Badge tone="sage">Step 2 of 3</Badge>
                      <h2 className="text-lg font-semibold text-[#222629] mt-1">
                        Choose Date &amp; Time Slot with {selectedTherapist.full_name}
                      </h2>
                      {selectedTherapist.availability && (
                        <p className="text-xs text-[#5A626A] mt-0.5">
                          General schedule: {selectedTherapist.availability}
                        </p>
                      )}
                    </div>

                    {loadingSlots ? (
                      <LoadingSpinner label="Loading available dates and slots..." />
                    ) : !availability || availability.available_dates.length === 0 ? (
                      <EmptyState
                        icon={Calendar}
                        title="No available appointment slots"
                        description={`${selectedTherapist.full_name} currently has no open appointment slots. Try selecting another therapist or check back later.`}
                      />
                    ) : (
                      <div className="space-y-5">
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-wider text-[#5A626A] mb-2">
                            Available Dates
                          </p>
                          <div className="flex flex-wrap gap-2">
                            {availability.available_dates.map((d) => {
                              const active = d.slot_date === selectedDate;
                              return (
                                <button
                                  key={d.slot_date}
                                  type="button"
                                  onClick={() => {
                                    setSelectedDate(d.slot_date);
                                    setSelectedSlotId(null);
                                  }}
                                  className={`px-3.5 py-2 rounded-xl border text-xs font-medium transition-colors cursor-pointer ${
                                    active
                                      ? 'bg-[#65558F] text-white border-[#65558F] shadow-xs'
                                      : 'bg-[#FAF9F6] text-[#222629] border-[#E5E1D8] hover:bg-white hover:border-[#65558F]/40'
                                  }`}
                                >
                                  <span>{formatSlotDate(d.slot_date)}</span>
                                  <span
                                    className={`ml-1.5 px-1.5 py-0.5 rounded-full text-[10px] font-semibold ${
                                      active
                                        ? 'bg-white/20 text-white'
                                        : 'bg-[#EAE4F7] text-[#55477B]'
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
                          <p className="text-xs font-semibold uppercase tracking-wider text-[#5A626A] mb-2">
                            Available Time Slots ({formatSlotDate(selectedDate)})
                          </p>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                            {visibleSlots.map((slot) => {
                              const isPicked = slot.id === selectedSlotId;
                              const modeMeta =
                                SESSION_MODE_META[slot.session_mode] || SESSION_MODE_META.video;
                              const ModeIcon = modeMeta.icon;
                              return (
                                <button
                                  key={slot.id}
                                  type="button"
                                  onClick={() => setSelectedSlotId(slot.id)}
                                  className={`text-left p-3.5 rounded-xl border transition-all cursor-pointer ${
                                    isPicked
                                      ? 'bg-[#F5F3FC] border-[#65558F] ring-2 ring-[#65558F]/20'
                                      : 'bg-[#FAF9F6] border-[#E5E1D8] hover:bg-white hover:border-[#D7CCE9]'
                                  }`}
                                >
                                  <div className="flex items-center justify-between gap-2">
                                    <span className="text-sm font-semibold text-[#222629] flex items-center gap-1.5">
                                      <Clock className="h-4 w-4 text-[#65558F]" />
                                      {formatTime12h(slot.start_time)} –{' '}
                                      {formatTime12h(slot.end_time)}
                                    </span>
                                    <Badge tone={isPicked ? 'lavender' : 'sage'}>
                                      <ModeIcon className="h-3 w-3" />
                                      <span>{modeMeta.shortLabel}</span>
                                    </Badge>
                                  </div>
                                  {slot.notes && (
                                    <p className="text-[11px] text-[#5A626A] mt-1.5">
                                      {slot.notes}
                                    </p>
                                  )}
                                </button>
                              );
                            })}
                          </div>
                        </div>
                      </div>
                    )}
                  </Card>

                  {/* Step 3: Booking Summary & Confirm */}
                  <Card className="lg:col-span-5 h-fit space-y-4">
                    <div>
                      <Badge tone="lavender">Step 3 of 3</Badge>
                      <h2 className="text-lg font-semibold text-[#222629] mt-1">
                        Confirm Appointment
                      </h2>
                    </div>

                    {!selectedSlot ? (
                      <div className="rounded-xl bg-[#FAF9F6] border border-dashed border-[#D7CCE9] p-5 text-center space-y-2">
                        <Clock className="h-7 w-7 text-[#65558F] mx-auto" />
                        <p className="text-sm font-medium text-[#222629]">
                          No time slot selected yet
                        </p>
                        <p className="text-xs text-[#5A626A]">
                          Pick an available date and time slot on the left to review and confirm
                          your booking.
                        </p>
                      </div>
                    ) : (
                      <form onSubmit={handleBook} className="space-y-4">
                        <div className="rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] p-4 space-y-2 text-xs">
                          <div className="flex justify-between gap-2">
                            <span className="text-[#5A626A]">Therapist</span>
                            <span className="font-semibold text-[#222629] text-right">
                              {selectedTherapist.full_name}
                            </span>
                          </div>
                          <div className="flex justify-between gap-2">
                            <span className="text-[#5A626A]">Date</span>
                            <span className="font-semibold text-[#222629]">
                              {formatSlotDate(selectedSlot.slot_date)}
                            </span>
                          </div>
                          <div className="flex justify-between gap-2">
                            <span className="text-[#5A626A]">Time</span>
                            <span className="font-semibold text-[#222629]">
                              {formatTime12h(selectedSlot.start_time)} –{' '}
                              {formatTime12h(selectedSlot.end_time)}
                            </span>
                          </div>
                          <div className="flex justify-between gap-2">
                            <span className="text-[#5A626A]">Session Mode</span>
                            <span className="font-semibold text-[#446554]">
                              {(
                                SESSION_MODE_META[selectedSlot.session_mode] ||
                                SESSION_MODE_META.video
                              ).label}
                            </span>
                          </div>
                        </div>

                        <div>
                          <label className="block text-xs font-medium text-[#222629] mb-1">
                            Reason / Topic for Session (Optional)
                          </label>
                          <textarea
                            rows={3}
                            maxLength={500}
                            value={bookingReason}
                            onChange={(e) => setBookingReason(e.target.value)}
                            placeholder="Share briefly what you'd like to discuss (e.g., stress management, sleep, CBT follow-up)."
                            className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-xs focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40"
                          />
                        </div>

                        <Button
                          type="submit"
                          variant="sage"
                          className="w-full"
                          disabled={bookingSubmitting}
                        >
                          <CheckCircle2 className="h-4 w-4" />
                          <span>
                            {bookingSubmitting ? 'Reserving Slot...' : 'Confirm & Book Slot'}
                          </span>
                        </Button>
                      </form>
                    )}
                  </Card>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      <RescheduleModal
        appointment={rescheduleTarget}
        onClose={() => setRescheduleTarget(null)}
        onRescheduled={handleRescheduled}
      />
    </AppShell>
  );
}
