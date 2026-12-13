import React, { useState } from 'react';
import {
  Bell,
  ChevronDown,
  ExternalLink,
  LogOut,
  Menu,
  Moon,
  Search,
  Settings,
  ShieldAlert,
  Sun,
  User,
} from 'lucide-react';
import { StatusBadge } from './ui';

export default function Header({
  currentLabel,
  globalSearch,
  setGlobalSearch,
  onSearchSubmit,
  masterControl,
  notifications = [],
  theme,
  toggleTheme,
  authStatus,
  onLogout,
  onNavigate,
  onOpenMobileSidebar,
}) {
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const banner = masterControl?.status_banner || 'STANDBY – AUTOMATION NOT STARTED';
  const isActive = masterControl?.system_mode === 'active';

  return (
    <header className="h-16 bg-[var(--bg-card)] border-b border-[var(--border-color)] px-4 lg:px-6 flex items-center justify-between gap-3 sticky top-0 z-30">
      {/* Left: Mobile Menu + Breadcrumb */}
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onOpenMobileSidebar}
          className="lg:hidden p-2 rounded-xl border border-[var(--border-color)] text-[var(--text-main)] cursor-pointer"
        >
          <Menu className="w-4 h-4" />
        </button>
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 text-[11px] text-[var(--text-secondary)]">
            <span>AI Job Search</span>
            <span>/</span>
            <span className="font-semibold text-[#6C5CE7] truncate">{currentLabel}</span>
          </div>
          <h1 className="text-sm font-bold text-[var(--text-main)] truncate hidden sm:block">
            {currentLabel}
          </h1>
        </div>
      </div>

      {/* Center: Global Search */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSearchSubmit();
        }}
        className="hidden md:block flex-1 max-w-md"
      >
        <div className="relative">
          <Search className="w-4 h-4 text-[var(--text-secondary)] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={globalSearch}
            onChange={(e) => setGlobalSearch(e.target.value)}
            placeholder="Search jobs, companies, skills or Job ID..."
            className="jobick-input w-full h-9 pl-9 pr-3 text-xs"
          />
        </div>
      </form>

      {/* Right: Status Pill + Controls */}
      <div className="flex items-center gap-2 sm:gap-3 shrink-0">
        {/* Monitoring Status Indicator */}
        <button
          onClick={() => onNavigate('monitoring')}
          className="hidden xl:inline-flex items-center gap-2 px-3 py-1.5 rounded-full border text-[11px] font-bold cursor-pointer"
          style={{
            backgroundColor: isActive ? 'rgba(34, 181, 115, 0.12)' : 'rgba(245, 166, 35, 0.14)',
            borderColor: isActive ? 'rgba(34, 181, 115, 0.35)' : 'rgba(245, 166, 35, 0.4)',
            color: isActive ? '#22B573' : '#C97B05',
          }}
        >
          <ShieldAlert className="w-3.5 h-3.5" />
          <span>{banner}</span>
        </button>

        {/* Light / Dark Theme Switch */}
        <button
          onClick={toggleTheme}
          title={theme === 'light' ? 'Switch to Dark Mode' : 'Switch to Light Mode'}
          className="w-9 h-9 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] flex items-center justify-center text-[var(--text-main)] cursor-pointer"
        >
          {theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
        </button>

        {/* Notifications Dropdown */}
        <div className="relative">
          <button
            onClick={() => {
              setNotifOpen(!notifOpen);
              setProfileOpen(false);
            }}
            className="w-9 h-9 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] flex items-center justify-center text-[var(--text-main)] relative cursor-pointer"
          >
            <Bell className="w-4 h-4" />
            {notifications.length > 0 && (
              <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[#6C5CE7] text-white text-[9px] font-bold flex items-center justify-center">
                {Math.min(9, notifications.length)}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 mt-2 w-80 jobick-card p-3 z-50">
              <div className="flex items-center justify-between pb-2 border-b border-[var(--border-color)]">
                <span className="text-xs font-bold text-[var(--text-main)]">Notifications & Activity</span>
                <span className="text-[10px] text-[var(--text-secondary)]">{notifications.length} event(s)</span>
              </div>
              <div className="max-h-80 overflow-y-auto divide-y divide-[var(--border-color)]">
                {notifications.length === 0 ? (
                  <p className="py-6 text-center text-xs text-[var(--text-secondary)]">
                    No activity yet — system is in STANDBY MODE.
                  </p>
                ) : (
                  notifications.slice(0, 8).map((n) => (
                    <div key={n.id} className="py-2.5 space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-[var(--text-main)] truncate">{n.title}</span>
                        <StatusBadge status={n.status} />
                      </div>
                      <p className="text-[11px] text-[var(--text-secondary)] truncate">{n.detail}</p>
                      <div className="text-[10px] text-[var(--text-secondary)]">
                        {n.timestamp ? new Date(n.timestamp).toLocaleString() : ''}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        {/* User Profile Avatar & Dropdown */}
        <div className="relative">
          <button
            onClick={() => {
              setProfileOpen(!profileOpen);
              setNotifOpen(false);
            }}
            className="flex items-center gap-2 pl-1.5 pr-2.5 py-1 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] cursor-pointer"
          >
            <div className="w-7 h-7 rounded-lg bg-[#6C5CE7] text-white text-xs font-bold flex items-center justify-center">
              RK
            </div>
            <div className="hidden sm:block text-left leading-tight">
              <div className="text-xs font-bold text-[var(--text-main)]">Ramesh</div>
              <div className="text-[10px] text-[var(--text-secondary)]">UI/UX Designer</div>
            </div>
            <ChevronDown className="w-3.5 h-3.5 text-[var(--text-secondary)]" />
          </button>

          {profileOpen && (
            <div className="absolute right-0 mt-2 w-60 jobick-card p-2 z-50 space-y-1">
              <div className="px-3 py-2 border-b border-[var(--border-color)]">
                <div className="text-xs font-bold text-[var(--text-main)]">Ramesh Krishna V</div>
                <div className="text-[11px] text-[var(--text-secondary)]">rameshkrishna062@gmail.com</div>
              </div>
              <a
                href="https://rameshvtrk.framer.ai"
                target="_blank"
                rel="noreferrer"
                className="flex items-center justify-between px-3 py-2 rounded-lg text-xs text-[var(--text-main)] hover:bg-[var(--bg-hover)]"
              >
                <span className="flex items-center gap-2">
                  <User className="w-3.5 h-3.5 text-[#6C5CE7]" /> View Portfolio
                </span>
                <ExternalLink className="w-3 h-3 text-[var(--text-secondary)]" />
              </a>
              <button
                onClick={() => {
                  setProfileOpen(false);
                  onNavigate('settings');
                }}
                className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-[var(--text-main)] hover:bg-[var(--bg-hover)] cursor-pointer"
              >
                <Settings className="w-3.5 h-3.5 text-[#6C5CE7]" /> Resume Profiles & Settings
              </button>
              {authStatus?.auth_required && (
                <button
                  onClick={() => {
                    setProfileOpen(false);
                    onLogout();
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-[#E85D75] hover:bg-[var(--bg-hover)] cursor-pointer"
                >
                  <LogOut className="w-3.5 h-3.5" /> Sign Out
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
