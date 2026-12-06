import React, { useEffect, useMemo, useState } from 'react';
import {
  Calendar,
  CalendarPlus,
  CheckCircle2,
  Clock,
  Lock,
  Plus,
  Trash2,
  Unlock,
  User,
  XCircle,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import {
  addDaysToDateString,
  formatSlotDate,
  formatTime12h,
  getTodayISTDateString,
  SESSION_MODE_META,
} from '../components/appointments/appointmentUtils';
import { appointmentService } from '../services/appointmentService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';

function SlotStatusBadge({ status }) {
  if (status === 'booked') return <Badge tone="lavender">Booked</Badge>;
  if (status === 'blocked') return <Badge tone="amber">Blocked</Badge>;
  return <Badge tone="sage">Available</Badge>;
}

export default function TherapistAppointments() {
  const todayStr = getTodayISTDateString();
  const tomorrowStr = addDaysToDateString(todayStr, 1);

  const [activeTab, setActiveTab] = useState('slots');
  const [createMode, setCreateMode] = useState('single'); // single | batch
  const [statusFilter, setStatusFilter] = useState('');

  const [slots, setSlots] = useState([]);
  const [appointmentsData, setAppointmentsData] = useState({
    upcoming: [],
    previous: [],
    counts: { upcoming: 0, previous: 0, total: 0 },
  });

  const [singleForm, setSingleForm] = useState({
    slot_date: tomorrowStr,
    start_time: '10:00',
    end_time: '10:50',
    session_mode: 'video',
    notes: '',
  });

  const [batchForm, setBatchForm] = useState({
    start_date: tomorrowStr,
    end_date: addDaysToDateString(tomorrowStr, 4),
    start_time: '10:00',
    end_time: '14:00',
    slot_duration_minutes: 50,
    break_minutes: 10,
    session_mode: 'video',
    weekdays_only: true,
    notes: '',
  });

  const [cancellingId, setCancellingId] = useState(null);
  const [cancelReason, setCancelReason] = useState('');
  const [blockOnCancel, setBlockOnCancel] = useState(false);

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState('');

  const { showToast } = useToast();

  const loadAll = async () => {
    setLoading(true);
    setError('');
    try {
      const [slotList, appts] = await Promise.all([
        appointmentService.getTherapistSlotsManage(),
        appointmentService.getTherapistAppointments(),
      ]);
      setSlots(slotList || []);
      setAppointmentsData(
        appts || { upcoming: [], previous: [], counts: { upcoming: 0, previous: 0, total: 0 } }
      );
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load appointment slots and bookings.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const stats = useMemo(() => {
    const availableUpcoming = slots.filter((s) => s.status === 'available' && !s.is_past).length;
    const blocked = slots.filter((s) => s.status === 'blocked' && !s.is_past).length;
    const upcomingBooked = appointmentsData.counts?.upcoming || 0;
    const completed = (appointmentsData.previous || []).filter(
      (a) => a.status === 'completed'
    ).length;
    return { availableUpcoming, blocked, upcomingBooked, completed };
  }, [slots, appointmentsData]);

  const groupedSlots = useMemo(() => {
    const filtered = statusFilter ? slots.filter((s) => s.status === statusFilter) : slots;
    const map = new Map();
    for (const s of filtered) {
      if (!map.has(s.slot_date)) map.set(s.slot_date, []);
      map.get(s.slot_date).push(s);
    }
    return Array.from(map.entries());
  }, [slots, statusFilter]);

  const handleCreateSingle = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await appointmentService.createSlot({
        ...singleForm,
        notes: singleForm.notes.trim() || null,
      });
      showToast('Appointment slot added.', 'success');
      setSingleForm((p) => ({ ...p, notes: '' }));
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not create appointment slot.'), 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreateBatch = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await appointmentService.createSlotsBatch({
        ...batchForm,
        slot_duration_minutes: Number(batchForm.slot_duration_minutes),
        break_minutes: Number(batchForm.break_minutes),
        notes: batchForm.notes.trim() || null,
      });
      showToast(
        `Created ${res.created_count} slot(s)${
          res.skipped_count > 0 ? ` (${res.skipped_count} skipped due to overlap/past)` : ''
        }.`,
        res.created_count > 0 ? 'success' : 'info'
      );
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not generate slots.'), 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleBlock = async (slot) => {
    const nextStatus = slot.status === 'blocked' ? 'available' : 'blocked';
    setBusyId(slot.id);
    try {
      await appointmentService.updateSlot(slot.id, { status: nextStatus });
      showToast(
        nextStatus === 'blocked' ? 'Slot blocked from booking.' : 'Slot reopened for booking.',
        'info'
      );
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not update slot status.'), 'error');
    } finally {
      setBusyId(null);
    }
  };

  const handleDeleteSlot = async (slotId) => {
    setBusyId(slotId);
    try {
      await appointmentService.deleteSlot(slotId);
      showToast('Slot removed.', 'info');
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not delete slot.'), 'error');
    } finally {
      setBusyId(null);
    }
  };

  const handleCompleteAppointment = async (appointmentId) => {
    setBusyId(appointmentId);
    try {
      await appointmentService.updateTherapistAppointmentStatus(appointmentId, {
        action: 'complete',
      });
      showToast('Appointment marked as completed.', 'success');
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not update appointment.'), 'error');
    } finally {
      setBusyId(null);
    }
  };

  const handleCancelAppointment = async (appointmentId) => {
    setBusyId(appointmentId);
    try {
      await appointmentService.updateTherapistAppointmentStatus(appointmentId, {
        action: 'cancel',
        reason: cancelReason,
        block_slot: blockOnCancel,
      });
      showToast('Appointment cancelled.', 'info');
      setCancellingId(null);
      setCancelReason('');
      setBlockOnCancel(false);
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not cancel appointment.'), 'error');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <AppShell
      title="Appointment Schedule & Slots"
      description="Create available consultation slots, block unavailable times, and manage patient bookings."
    >
      {loading ? (
        <LoadingSpinner label="Loading appointment schedule..." />
      ) : error ? (
        <Card className="border-rose-200 bg-rose-50/70">
          <p className="text-sm text-rose-800 mb-3">{error}</p>
          <Button variant="outline" size="sm" onClick={loadAll}>
            Retry
          </Button>
        </Card>
      ) : (
        <div className="space-y-6">
          {/* Summary Stats */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card padding="p-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                Open Slots
              </p>
              <p className="text-2xl font-bold text-[#446554] mt-1">{stats.availableUpcoming}</p>
              <p className="text-[11px] text-[#5A626A]">Upcoming bookable slots</p>
            </Card>
            <Card padding="p-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                Booked Sessions
              </p>
              <p className="text-2xl font-bold text-[#65558F] mt-1">{stats.upcomingBooked}</p>
              <p className="text-[11px] text-[#5A626A]">Upcoming patient appointments</p>
            </Card>
            <Card padding="p-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                Completed
              </p>
              <p className="text-2xl font-bold text-[#222629] mt-1">{stats.completed}</p>
              <p className="text-[11px] text-[#5A626A]">Past completed sessions</p>
            </Card>
            <Card padding="p-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                Blocked Slots
              </p>
              <p className="text-2xl font-bold text-amber-700 mt-1">{stats.blocked}</p>
              <p className="text-[11px] text-[#5A626A]">Held / unavailable</p>
            </Card>
          </div>

          {/* Tabs */}
          <div className="inline-flex p-1 rounded-2xl bg-white border border-[#E5E1D8]">
            <button
              type="button"
              onClick={() => setActiveTab('slots')}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium transition-colors cursor-pointer ${
                activeTab === 'slots'
                  ? 'bg-[#65558F] text-white'
                  : 'text-[#5A626A] hover:text-[#222629]'
              }`}
            >
              <CalendarPlus className="h-4 w-4" />
              <span>Manage Slots</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('appointments')}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium transition-colors cursor-pointer ${
                activeTab === 'appointments'
                  ? 'bg-[#65558F] text-white'
                  : 'text-[#5A626A] hover:text-[#222629]'
              }`}
            >
              <Calendar className="h-4 w-4" />
              <span>Patient Appointments</span>
              {stats.upcomingBooked > 0 && (
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                    activeTab === 'appointments'
                      ? 'bg-white text-[#65558F]'
                      : 'bg-[#F5F3FC] text-[#65558F]'
                  }`}
                >
                  {stats.upcomingBooked}
                </span>
              )}
            </button>
          </div>

          {activeTab === 'slots' ? (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Slot Creation Panel */}
              <Card className="lg:col-span-5 h-fit space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-base font-semibold text-[#222629]">Publish Availability</h2>
                  <div className="inline-flex p-0.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] text-xs">
                    <button
                      type="button"
                      onClick={() => setCreateMode('single')}
                      className={`px-2.5 py-1 rounded-lg font-medium cursor-pointer ${
                        createMode === 'single'
                          ? 'bg-white text-[#65558F] shadow-2xs'
                          : 'text-[#5A626A]'
                      }`}
                    >
                      Single Slot
                    </button>
                    <button
                      type="button"
                      onClick={() => setCreateMode('batch')}
                      className={`px-2.5 py-1 rounded-lg font-medium cursor-pointer ${
                        createMode === 'batch'
                          ? 'bg-white text-[#65558F] shadow-2xs'
                          : 'text-[#5A626A]'
                      }`}
                    >
                      Batch Schedule
                    </button>
                  </div>
                </div>

                {createMode === 'single' ? (
                  <form onSubmit={handleCreateSingle} className="space-y-3.5">
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">Date *</label>
                      <input
                        type="date"
                        required
                        min={todayStr}
                        value={singleForm.slot_date}
                        onChange={(e) =>
                          setSingleForm((p) => ({ ...p, slot_date: e.target.value }))
                        }
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                      />
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-[#222629] mb-1">
                          Start Time *
                        </label>
                        <input
                          type="time"
                          required
                          value={singleForm.start_time}
                          onChange={(e) =>
                            setSingleForm((p) => ({ ...p, start_time: e.target.value }))
                          }
                          className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-[#222629] mb-1">
                          End Time *
                        </label>
                        <input
                          type="time"
                          required
                          value={singleForm.end_time}
                          onChange={(e) =>
                            setSingleForm((p) => ({ ...p, end_time: e.target.value }))
                          }
                          className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                        />
                      </div>
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Session Mode
                      </label>
                      <select
                        value={singleForm.session_mode}
                        onChange={(e) =>
                          setSingleForm((p) => ({ ...p, session_mode: e.target.value }))
                        }
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                      >
                        <option value="video">Video Session</option>
                        <option value="audio">Audio Call</option>
                        <option value="in_person">In-Person Visit</option>
                      </select>
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Slot Note (Optional)
                      </label>
                      <input
                        type="text"
                        maxLength={300}
                        value={singleForm.notes}
                        onChange={(e) => setSingleForm((p) => ({ ...p, notes: e.target.value }))}
                        placeholder="e.g., Initial consultation, Follow-up"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                      />
                    </div>

                    <Button type="submit" className="w-full" disabled={submitting}>
                      <Plus className="h-4 w-4" />
                      <span>{submitting ? 'Adding Slot...' : 'Add Appointment Slot'}</span>
                    </Button>
                  </form>
                ) : (
                  <form onSubmit={handleCreateBatch} className="space-y-3.5">
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-[#222629] mb-1">
                          From Date *
                        </label>
                        <input
                          type="date"
                          required
                          min={todayStr}
                          value={batchForm.start_date}
                          onChange={(e) =>
                            setBatchForm((p) => ({ ...p, start_date: e.target.value }))
                          }
                          className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-[#222629] mb-1">
                          To Date *
                        </label>
                        <input
                          type="date"
                          required
                          min={batchForm.start_date || todayStr}
                          value={batchForm.end_date}
                          onChange={(e) =>
                            setBatchForm((p) => ({ ...p, end_date: e.target.value }))
                          }
                          className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-[#222629] mb-1">
                          Daily Start *
                        </label>
                        <input
                          type="time"
                          required
                          value={batchForm.start_time}
                          onChange={(e) =>
                            setBatchForm((p) => ({ ...p, start_time: e.target.value }))
                          }
                          className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-[#222629] mb-1">
                          Daily End *
                        </label>
                        <input
                          type="time"
                          required
                          value={batchForm.end_time}
                          onChange={(e) =>
                            setBatchForm((p) => ({ ...p, end_time: e.target.value }))
                          }
                          className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-[#222629] mb-1">
                          Slot Duration
                        </label>
                        <select
                          value={batchForm.slot_duration_minutes}
                          onChange={(e) =>
                            setBatchForm((p) => ({
                              ...p,
                              slot_duration_minutes: Number(e.target.value),
                            }))
                          }
                          className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                        >
                          <option value={30}>30 minutes</option>
                          <option value={45}>45 minutes</option>
                          <option value={50}>50 minutes</option>
                          <option value={60}>60 minutes</option>
                        </select>
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-[#222629] mb-1">
                          Break Between
                        </label>
                        <select
                          value={batchForm.break_minutes}
                          onChange={(e) =>
                            setBatchForm((p) => ({
                              ...p,
                              break_minutes: Number(e.target.value),
                            }))
                          }
                          className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                        >
                          <option value={0}>No break</option>
                          <option value={10}>10 minutes</option>
                          <option value={15}>15 minutes</option>
                          <option value={30}>30 minutes</option>
                        </select>
                      </div>
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Session Mode
                      </label>
                      <select
                        value={batchForm.session_mode}
                        onChange={(e) =>
                          setBatchForm((p) => ({ ...p, session_mode: e.target.value }))
                        }
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                      >
                        <option value="video">Video Session</option>
                        <option value="audio">Audio Call</option>
                        <option value="in_person">In-Person Visit</option>
                      </select>
                    </div>

                    <label className="flex items-center gap-2 text-xs text-[#222629] cursor-pointer">
                      <input
                        type="checkbox"
                        checked={batchForm.weekdays_only}
                        onChange={(e) =>
                          setBatchForm((p) => ({ ...p, weekdays_only: e.target.checked }))
                        }
                        className="rounded border-[#C3D8CB] text-[#446554]"
                      />
                      <span>Generate on weekdays only (Mon–Fri)</span>
                    </label>

                    <Button type="submit" variant="sage" className="w-full" disabled={submitting}>
                      <CalendarPlus className="h-4 w-4" />
                      <span>{submitting ? 'Generating...' : 'Generate Slots'}</span>
                    </Button>
                  </form>
                )}
              </Card>

              {/* Existing Slots List */}
              <Card className="lg:col-span-7 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-base font-semibold text-[#222629]">Your Time Slots</h2>
                    <p className="text-xs text-[#5A626A]">
                      Users can only book slots marked Available. Overlapping slots are prevented.
                    </p>
                  </div>
                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="px-3 py-1.5 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-xs"
                  >
                    <option value="">All Statuses</option>
                    <option value="available">Available</option>
                    <option value="booked">Booked</option>
                    <option value="blocked">Blocked</option>
                  </select>
                </div>

                {groupedSlots.length === 0 ? (
                  <EmptyState
                    icon={Clock}
                    title="No appointment slots yet"
                    description="Create a single slot or batch-generate your schedule on the left so users can book appointments with you."
                  />
                ) : (
                  <div className="space-y-4 max-h-[600px] overflow-y-auto pr-1">
                    {groupedSlots.map(([dateKey, daySlots]) => (
                      <div key={dateKey} className="space-y-2">
                        <h3 className="text-xs font-semibold uppercase tracking-wider text-[#5A626A] sticky top-0 bg-white py-1">
                          {formatSlotDate(dateKey)} ({daySlots.length})
                        </h3>
                        <div className="space-y-2">
                          {daySlots.map((slot) => {
                            const modeMeta =
                              SESSION_MODE_META[slot.session_mode] || SESSION_MODE_META.video;
                            const ModeIcon = modeMeta.icon;
                            return (
                              <div
                                key={slot.id}
                                className="p-3 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] flex flex-wrap items-center justify-between gap-3"
                              >
                                <div className="space-y-1">
                                  <div className="flex flex-wrap items-center gap-2">
                                    <span className="text-sm font-semibold text-[#222629]">
                                      {formatTime12h(slot.start_time)} –{' '}
                                      {formatTime12h(slot.end_time)}
                                    </span>
                                    <SlotStatusBadge status={slot.status} />
                                    <Badge tone="neutral">
                                      <ModeIcon className="h-3 w-3" />
                                      <span>{modeMeta.shortLabel}</span>
                                    </Badge>
                                    {slot.is_past && <Badge tone="neutral">Past</Badge>}
                                  </div>
                                  {slot.booked_patient_name && (
                                    <p className="text-xs text-[#55477B] font-medium flex items-center gap-1.5">
                                      <User className="h-3.5 w-3.5" />
                                      <span>
                                        Booked by {slot.booked_patient_name} ({slot.booked_reference})
                                      </span>
                                    </p>
                                  )}
                                  {slot.notes && (
                                    <p className="text-[11px] text-[#5A626A]">{slot.notes}</p>
                                  )}
                                </div>

                                {slot.status !== 'booked' && (
                                  <div className="flex items-center gap-1.5">
                                    <Button
                                      size="sm"
                                      variant="outline"
                                      disabled={busyId === slot.id}
                                      onClick={() => handleToggleBlock(slot)}
                                    >
                                      {slot.status === 'blocked' ? (
                                        <>
                                          <Unlock className="h-3.5 w-3.5" />
                                          <span>Unblock</span>
                                        </>
                                      ) : (
                                        <>
                                          <Lock className="h-3.5 w-3.5" />
                                          <span>Block</span>
                                        </>
                                      )}
                                    </Button>
                                    <Button
                                      size="sm"
                                      variant="ghost"
                                      className="text-rose-700 hover:bg-rose-50"
                                      disabled={busyId === slot.id}
                                      onClick={() => handleDeleteSlot(slot.id)}
                                      aria-label="Delete slot"
                                    >
                                      <Trash2 className="h-3.5 w-3.5" />
                                    </Button>
                                  </div>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          ) : (
            /* Patient Appointments Tab */
            <div className="space-y-6">
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-lg font-semibold text-[#222629]">
                    Upcoming Patient Appointments
                  </h2>
                  <Badge tone="lavender">{appointmentsData.upcoming.length} upcoming</Badge>
                </div>

                {appointmentsData.upcoming.length === 0 ? (
                  <EmptyState
                    icon={Calendar}
                    title="No upcoming booked appointments"
                    description="When patients reserve your open slots, their upcoming sessions will appear here."
                  />
                ) : (
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    {appointmentsData.upcoming.map((appt) => {
                      const modeMeta =
                        SESSION_MODE_META[appt.session_mode] || SESSION_MODE_META.video;
                      const ModeIcon = modeMeta.icon;
                      const isCancelling = cancellingId === appt.id;
                      return (
                        <Card key={appt.id} className="space-y-3" padding="p-5">
                          <div className="flex items-start justify-between gap-3">
                            <div>
                              <div className="flex items-center gap-2 mb-1">
                                <Badge tone="lavender">Confirmed</Badge>
                                <span className="text-[11px] font-mono text-[#5A626A]">
                                  {appt.booking_reference}
                                </span>
                              </div>
                              <h3 className="text-base font-semibold text-[#222629]">
                                {appt.patient_name}
                              </h3>
                            </div>
                            <div className="text-right text-xs">
                              <p className="font-semibold text-[#222629]">
                                {formatSlotDate(appt.appointment_date)}
                              </p>
                              <p className="text-[#5A626A]">
                                {formatTime12h(appt.start_time)} – {formatTime12h(appt.end_time)}
                              </p>
                              <Badge tone="neutral" className="mt-1">
                                <ModeIcon className="h-3 w-3" />
                                <span>{modeMeta.shortLabel}</span>
                              </Badge>
                            </div>
                          </div>

                          {appt.reason && (
                            <p className="text-xs text-[#5A626A] bg-[#FAF9F6] p-3 rounded-xl border border-[#E5E1D8]">
                              <strong className="text-[#222629]">Patient note:</strong>{' '}
                              {appt.reason}
                            </p>
                          )}

                          {isCancelling ? (
                            <div className="p-3 rounded-xl bg-rose-50/70 border border-rose-200 space-y-2.5">
                              <input
                                type="text"
                                value={cancelReason}
                                onChange={(e) => setCancelReason(e.target.value)}
                                placeholder="Reason for cancelling (optional)"
                                className="w-full rounded-xl border border-rose-200 bg-white px-3 py-2 text-xs"
                              />
                              <label className="flex items-center gap-2 text-xs text-rose-900 cursor-pointer">
                                <input
                                  type="checkbox"
                                  checked={blockOnCancel}
                                  onChange={(e) => setBlockOnCancel(e.target.checked)}
                                />
                                <span>Block this time slot so others cannot re-book it</span>
                              </label>
                              <div className="flex gap-2">
                                <Button
                                  size="sm"
                                  variant="danger"
                                  disabled={busyId === appt.id}
                                  onClick={() => handleCancelAppointment(appt.id)}
                                >
                                  Confirm Cancel
                                </Button>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => {
                                    setCancellingId(null);
                                    setCancelReason('');
                                    setBlockOnCancel(false);
                                  }}
                                >
                                  Keep
                                </Button>
                              </div>
                            </div>
                          ) : (
                            <div className="flex flex-wrap gap-2 pt-2 border-t border-[#E5E1D8]">
                              <Button
                                size="sm"
                                variant="sage"
                                disabled={busyId === appt.id}
                                onClick={() => handleCompleteAppointment(appt.id)}
                              >
                                <CheckCircle2 className="h-3.5 w-3.5" />
                                <span>Mark Completed</span>
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                className="text-rose-700 border-rose-200 hover:bg-rose-50"
                                onClick={() => {
                                  setCancellingId(appt.id);
                                  setCancelReason('');
                                  setBlockOnCancel(false);
                                }}
                              >
                                <XCircle className="h-3.5 w-3.5" />
                                <span>Cancel Session</span>
                              </Button>
                            </div>
                          )}
                        </Card>
                      );
                    })}
                  </div>
                )}
              </div>

              {appointmentsData.previous.length > 0 && (
                <div className="space-y-3">
                  <h2 className="text-base font-semibold text-[#222629]">
                    Previous &amp; Cancelled Sessions ({appointmentsData.previous.length})
                  </h2>
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    {appointmentsData.previous.map((appt) => (
                      <Card key={appt.id} padding="p-4" className="space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <div>
                            <p className="text-sm font-semibold text-[#222629]">
                              {appt.patient_name}
                            </p>
                            <p className="text-[11px] font-mono text-[#5A626A]">
                              {appt.booking_reference}
                            </p>
                          </div>
                          <Badge
                            tone={
                              appt.status === 'completed'
                                ? 'sage'
                                : appt.status === 'cancelled'
                                  ? 'rose'
                                  : 'neutral'
                            }
                          >
                            {appt.status === 'completed'
                              ? 'Completed'
                              : appt.status === 'cancelled'
                                ? 'Cancelled'
                                : 'Past'}
                          </Badge>
                        </div>
                        <p className="text-xs text-[#5A626A]">
                          {formatSlotDate(appt.appointment_date)} &bull;{' '}
                          {formatTime12h(appt.start_time)} – {formatTime12h(appt.end_time)}
                        </p>
                        {appt.cancellation_reason && (
                          <p className="text-xs text-rose-800">
                            Cancellation reason: {appt.cancellation_reason}
                          </p>
                        )}
                      </Card>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
