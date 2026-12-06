import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  HeartHandshake,
  HeartPulse,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageCircleHeart,
  MessageSquare,
  Settings,
  Sparkles,
  Stethoscope,
  User,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { therapistService } from '../../services/therapistService';

const USER_NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/chat', label: 'AI Support Chat', icon: MessageCircleHeart },
  { to: '/assessments', label: 'Assessments', icon: ClipboardCheck },
  { to: '/exercises', label: 'CBT Exercises', icon: Sparkles },
  { to: '/progress', label: 'My Progress', icon: Activity },
  { to: '/my-therapist', label: 'My Therapist', icon: HeartHandshake, showUnread: true },
  { to: '/appointments', label: 'Appointments', icon: CalendarDays },
  { to: '/profile', label: 'My Profile', icon: User },
];

const THERAPIST_NAV_ITEMS = [
  { to: '/therapist/dashboard', label: 'Overview', icon: LayoutDashboard },
  { to: '/therapist/appointments', label: 'Appointments', icon: CalendarDays },
  { to: '/therapist/patients', label: 'My Patients', icon: Users },
  { to: '/therapist/messages', label: 'Messages', icon: MessageSquare, showUnread: true },
  { to: '/therapist/profile', label: 'Professional Profile', icon: Stethoscope },
];

export function AppShell({ title, description, headerActions, children }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [unreadMessages, setUnreadMessages] = useState(0);
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const isTherapist = user?.role === 'therapist';
  const navItems = isTherapist ? THERAPIST_NAV_ITEMS : USER_NAV_ITEMS;
  const homePath = isTherapist ? '/therapist/dashboard' : '/dashboard';
  const profilePath = isTherapist ? '/therapist/profile' : '/profile';

  useEffect(() => {
    let active = true;
    if (!user) return;
    therapistService
      .getUnreadCount()
      .then((res) => {
        if (active) setUnreadMessages(res.unread_count || 0);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user, location.pathname]);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const isActive = (path) =>
    location.pathname === path || location.pathname.startsWith(`${path}/`);

  const SidebarContent = ({ isMobile = false }) => (
    <div className="flex flex-col h-full bg-white border-r border-[#E5E1D8]">
      {/* Brand */}
      <div className="flex items-center justify-between px-4 h-16 border-b border-[#E5E1D8]">
        <Link to={homePath} className="flex items-center gap-2.5 min-w-0">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-[#65558F] to-[#597E6B] text-white flex items-center justify-center shrink-0 shadow-sm">
            <HeartPulse className="h-5 w-5" />
          </div>
          {(!collapsed || isMobile) && (
            <div className="truncate">
              <span className="font-bold text-base tracking-tight text-[#222629] block leading-tight">
                MindCare AI
              </span>
              <span className="text-[11px] text-[#5A626A] block">
                {isTherapist ? 'Therapist Portal' : 'Well-Being Companion'}
              </span>
            </div>
          )}
        </Link>

        {isMobile ? (
          <button
            onClick={() => setMobileOpen(false)}
            className="p-1.5 rounded-lg text-[#5A626A] hover:bg-[#FAF9F6]"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        ) : (
          <button
            onClick={() => setCollapsed((c) => !c)}
            className="hidden lg:flex p-1.5 rounded-lg text-[#5A626A] hover:bg-[#F5F3FC] hover:text-[#65558F]"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        )}
      </div>

      {/* Primary Nav */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = isActive(item.to);
          const showBadge = item.showUnread && unreadMessages > 0;
          return (
            <Link
              key={item.to}
              to={item.to}
              onClick={() => isMobile && setMobileOpen(false)}
              title={collapsed && !isMobile ? item.label : undefined}
              className={`flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                active
                  ? 'bg-[#F5F3FC] text-[#55477B] border border-[#D7CCE9]/70 shadow-2xs'
                  : 'text-[#5A626A] hover:bg-[#FAF9F6] hover:text-[#222629]'
              }`}
            >
              <span className="flex items-center gap-3 min-w-0">
                <Icon className={`h-4.5 w-4.5 shrink-0 ${active ? 'text-[#65558F]' : ''}`} />
                {(!collapsed || isMobile) && <span className="truncate">{item.label}</span>}
              </span>
              {showBadge && (!collapsed || isMobile) && (
                <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#65558F] text-white">
                  {unreadMessages}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Bottom Settings, User & Logout */}
      <div className="p-3 border-t border-[#E5E1D8] space-y-1.5 bg-[#FAF9F6]/60">
        {!isTherapist && (
          <Link
            to="/profile?tab=privacy"
            onClick={() => isMobile && setMobileOpen(false)}
            title={collapsed && !isMobile ? 'Settings & Privacy' : undefined}
            className="flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium text-[#5A626A] hover:bg-white hover:text-[#222629] transition-colors"
          >
            <Settings className="h-4.5 w-4.5 shrink-0" />
            {(!collapsed || isMobile) && <span className="truncate">Settings &amp; Privacy</span>}
          </Link>
        )}

        {user && (
          <div className="flex items-center gap-2.5 px-3 py-2 rounded-xl bg-white border border-[#E5E1D8]">
            <div className="h-8 w-8 rounded-full bg-[#EAE4F7] text-[#55477B] font-semibold text-xs flex items-center justify-center shrink-0">
              {user.full_name?.charAt(0)?.toUpperCase() || 'U'}
            </div>
            {(!collapsed || isMobile) && (
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold text-[#222629] truncate">{user.full_name}</p>
                <p className="text-[11px] text-[#5A626A] truncate">
                  {isTherapist ? 'Therapist Account' : user.email}
                </p>
              </div>
            )}
          </div>
        )}

        <button
          onClick={handleLogout}
          title={collapsed && !isMobile ? 'Logout' : undefined}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium text-rose-700 hover:bg-rose-50 transition-colors cursor-pointer"
        >
          <LogOut className="h-4.5 w-4.5 shrink-0" />
          {(!collapsed || isMobile) && <span>Logout</span>}
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#FAF9F6]">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:block shrink-0 transition-all duration-200 sticky top-0 h-screen ${
          collapsed ? 'w-[76px]' : 'w-64'
        }`}
      >
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/30 backdrop-blur-[1px]"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative w-72 max-w-[85vw] h-full z-10 shadow-xl">
            <SidebarContent isMobile />
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 bg-[#FAF9F6]/90 backdrop-blur-md border-b border-[#E5E1D8] px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-xl border border-[#E5E1D8] bg-white text-[#222629]"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="text-lg sm:text-xl font-semibold text-[#222629] truncate">{title}</h1>
              {description && (
                <p className="text-xs text-[#5A626A] truncate hidden sm:block">{description}</p>
              )}
            </div>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            {headerActions}
            <Link
              to={profilePath}
              className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-white border border-[#E5E1D8] hover:border-[#D7CCE9] transition-colors"
            >
              <div className="h-6 w-6 rounded-full bg-[#EAE4F7] text-[#55477B] text-xs font-semibold flex items-center justify-center">
                {user?.full_name?.charAt(0)?.toUpperCase() || 'U'}
              </div>
              <span className="text-xs font-medium text-[#222629] max-w-[120px] truncate">
                {user?.full_name}
              </span>
            </Link>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
