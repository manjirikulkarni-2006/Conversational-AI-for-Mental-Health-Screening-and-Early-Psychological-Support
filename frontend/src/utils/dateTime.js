
const parseUTC = (timestamp) => {
  if (!timestamp) return null;

  // Treat timestamps without an explicit timezone as UTC.
  const value =
    typeof timestamp === 'string' &&
    !/(Z|[+-]\d{2}:?\d{2})$/i.test(timestamp)
      ? `${timestamp}Z`
      : timestamp;

  const date = new Date(value);

  return Number.isNaN(date.getTime()) ? null : date;
};

export const formatDateTime = (timestamp) => {
  const date = parseUTC(timestamp);
  if (!date) return '';

  return date.toLocaleString('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  });
};

export const formatDate = (timestamp) => {
  const date = parseUTC(timestamp);
  if (!date) return '';

  return date.toLocaleDateString('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
};
export const formatTime = (timestamp) => {
  const date = parseUTC(timestamp);
  if (!date) return '';

  return date.toLocaleTimeString('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  });
};