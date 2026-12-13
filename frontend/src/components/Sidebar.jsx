import React from 'react';
import {
  Activity,
  Briefcase,
  Building2,
  CalendarClock,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Cpu,
  FileSpreadsheet,
  Globe,
  Layers,
  LayoutDashboard,
  Linkedin,
  Mail,
  MessageSquare,
  Search,
  Settings,
  Terminal,
  UserCheck,
  Users,
  X,
} from 'lucide-react';

export const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard, scope: 'core' },
  { id: 'monitoring', label: 'Live Job Monitoring', icon: Activity, scope: 'core' },
  { id: 'multi-portal', label: 'Multi-Portal Job Search', icon: Globe, scope: 'core' },
  { id: 'all-jobs', label: 'All Jobs', icon: Layers, scope: 'core' },
  { id: 'ai-matching', label: 'AI Job Matching', icon: Cpu, scope: 'core' },
  { id: 'excel', label: 'Excel Management', icon: FileSpreadsheet, scope: 'core' },
  { id: 'logs', label: 'Search History & Logs', icon: Terminal, scope: 'core' },
  { id: 'settings', label: 'Integrations & Settings', icon: Settings, scope: 'core' },
  { id: 'linkedin-posts', label: 'LinkedIn Job Posts', icon: Linkedin, scope: 'outreach' },
  { id: 'linkedin-posters', label: 'LinkedIn Job Posters', icon: UserCheck, scope: 'outreach' },
  { id: 'recruiters', label: 'Recruiter Discovery', icon: Users, scope: 'outreach' },
  { id: 'approval', label: 'Application Approval Queue', icon: CheckCircle2, scope: 'outreach' },
  { id: 'tracker', label: 'Application Tracker', icon: ClipboardList, scope: 'outreach' },
  { id: 'linkedin-dms', label: 'LinkedIn DM Management', icon: MessageSquare, scope: 'outreach' },
  { id: 'naukri-apps', label: 'Naukri Applications', icon: Briefcase, scope: 'outreach' },
  { id: 'company-apps', label: 'Company Website Applications', icon: Building2, scope: 'outreach' },
  { id: 'gmail-drafts', label: 'Email Drafts', icon: Mail, scope: 'outreach' },
  { id: 'follow-ups', label: 'Follow-up Tracker', icon: CalendarClock, scope: 'outreach' },
];

export default function Sidebar({
  activeTab,
  setActiveTab,
  pendingCount,
  collapsed,
  setCollapsed,
  mobileOpen,
  setMobileOpen,
  publicDiscoveryOnly = true,
}) {
  const visibleItems = publicDiscoveryOnly
    ? NAV_ITEMS.filter((item) => item.scope === 'core')
    : NAV_ITEMS;
  const navContent = (isCollapsed) => (
    <div className="flex flex-col h-full bg-[var(--bg-card)] border-r border-[var(--border-color)]">
      <div className="h-16 px-4 border-b border-[var(--border-color)] flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-9 h-9 rounded-xl bg-[#6C5CE7] text-white font-extrabold flex items-center justify-center shrink-0 shadow-sm">
            AI
          </div>
          {!isCollapsed && (
            <div className="min-w-0">
              <div className="text-sm font-extrabold text-[var(--text-main)] truncate">AI Job Search</div>
              <div className="text-[10px] font-medium text-[var(--text-secondary)] truncate">
                {publicDiscoveryOnly ? 'Public Discovery + Excel' : '10-Portal Automation OS'}
              </div>
            </div>
          )}
        </div>

        <button
          onClick={() => setCollapsed(!collapsed)}
          title={isCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
          className="hidden lg:flex p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-[var(--text-secondary)] cursor-pointer"
        >
          {isCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-[var(--text-secondary)] cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto p-3 space-y-1">
        {visibleItems.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                setActiveTab(item.id);
                setMobileOpen(false);
              }}
              title={isCollapsed ? item.label : undefined}
              className={`relative w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-xs font-semibold transition-colors cursor-pointer ${
                active
                  ? 'text-[#6C5CE7]'
                  : 'text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-main)]'
              }`}
              style={active ? { backgroundColor: 'var(--primary-soft)' } : undefined}
            >
              {active && <span className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-[#6C5CE7]" />}
              <span className="flex items-center gap-3 min-w-0">
                <Icon className="w-4 h-4 shrink-0" style={{ color: active ? '#6C5CE7' : 'currentColor' }} />
                {!isCollapsed && <span className="truncate">{item.label}</span>}
              </span>
              {!isCollapsed && item.id === 'approval' && pendingCount > 0 && (
                <span className="px-2 py-0.5 text-[10px] font-bold rounded-full bg-[#F5A623]/15 text-[#D98A0C]">
                  {pendingCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {!isCollapsed && (
        <div className="p-3.5 border-t border-[var(--border-color)] text-[11px]">
          <div className="p-3 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
            <div className="font-semibold text-[var(--text-main)]">10 Job Sources • 2 Cities</div>
            <div className="text-[var(--text-secondary)] mt-0.5">Bangalore & Chennai • ₹6.5–8 LPA</div>
            <a
              href="https://rameshvtrk.framer.ai"
              target="_blank"
              rel="noreferrer"
              className="text-[#6C5CE7] font-semibold hover:underline inline-block mt-1"
            >
              rameshvtrk.framer.ai
            </a>
          </div>
        </div>
      )}
    </div>
  );

  return (
    <>
      <aside
        className={`hidden lg:block shrink-0 h-screen sticky top-0 transition-all duration-200 ${
          collapsed ? 'w-[76px]' : 'w-64'
        }`}
      >
        {navContent(collapsed)}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex bg-black/40 backdrop-blur-[2px]">
          <div className="w-64 h-full">{navContent(false)}</div>
          <div className="flex-1" onClick={() => setMobileOpen(false)} />
        </div>
      )}
    </>
  );
}
