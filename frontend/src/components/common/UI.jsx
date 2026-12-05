import React from 'react';

export function Card({ children, className = '', padding = 'p-6' }) {
  return (
    <div
      className={`bg-white/95 rounded-2xl border border-[#E5E1D8] shadow-[0_2px_12px_-4px_rgba(34,38,41,0.06)] ${padding} ${className}`}
    >
      {children}
    </div>
  );
}

export function Button({
  children,
  variant = 'primary',
  size = 'md',
  className = '',
  disabled = false,
  type = 'button',
  ...props
}) {
  const base =
    'inline-flex items-center justify-center gap-2 font-medium rounded-xl transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer';

  const variants = {
    primary:
      'bg-[#65558F] hover:bg-[#55477B] text-white focus:ring-[#7B6BA8] shadow-sm',
    sage:
      'bg-[#446554] hover:bg-[#375345] text-white focus:ring-[#597E6B] shadow-sm',
    secondary:
      'bg-[#F5F3FC] hover:bg-[#EAE4F7] text-[#4C3E73] border border-[#D7CCE9] focus:ring-[#7B6BA8]',
    outline:
      'bg-white hover:bg-[#FAF9F6] text-[#222629] border border-[#E5E1D8] focus:ring-[#7B6BA8]',
    danger:
      'bg-rose-600 hover:bg-rose-700 text-white focus:ring-rose-500 shadow-sm',
    ghost:
      'bg-transparent hover:bg-[#F5F3FC] text-[#5A626A] hover:text-[#222629] focus:ring-[#7B6BA8]',
  };

  const sizes = {
    sm: 'text-xs px-3 py-1.5',
    md: 'text-sm px-4 py-2.5',
    lg: 'text-base px-5 py-3',
  };

  return (
    <button
      type={type}
      disabled={disabled}
      className={`${base} ${variants[variant] || variants.primary} ${sizes[size] || sizes.md} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function Badge({ children, tone = 'lavender', className = '' }) {
  const tones = {
    lavender: 'bg-[#F5F3FC] text-[#55477B] border-[#D7CCE9]',
    sage: 'bg-[#F0F5F2] text-[#375345] border-[#C3D8CB]',
    amber: 'bg-amber-50 text-amber-800 border-amber-200',
    rose: 'bg-rose-50 text-rose-800 border-rose-200',
    neutral: 'bg-[#F6F3EC] text-[#5A626A] border-[#E5E1D8]',
  };
  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium border ${tones[tone] || tones.neutral} ${className}`}
    >
      {children}
    </span>
  );
}

export function LoadingSpinner({ label = 'Loading...', className = '' }) {
  return (
    <div className={`flex flex-col items-center justify-center py-12 gap-3 text-[#5A626A] ${className}`}>
      <div className="h-8 w-8 rounded-full border-3 border-[#EAE4F7] border-t-[#65558F] animate-spin" />
      <span className="text-sm font-medium">{label}</span>
    </div>
  );
}

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-10 px-6 rounded-2xl border border-dashed border-[#D7CCE9] bg-[#FAF9F6]">
      {Icon && (
        <div className="h-12 w-12 rounded-2xl bg-[#F5F3FC] text-[#65558F] flex items-center justify-center mb-3">
          <Icon className="h-6 w-6" />
        </div>
      )}
      <h3 className="text-base font-semibold text-[#222629] mb-1">{title}</h3>
      <p className="text-sm text-[#5A626A] max-w-md mb-4">{description}</p>
      {action}
    </div>
  );
}
