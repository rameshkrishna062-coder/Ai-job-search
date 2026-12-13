import React from 'react';
import {
  Bookmark,
  Briefcase,
  Calendar,
  ExternalLink,
  Eye,
  FilePlus2,
  MapPin,
  Search,
  TrendingUp,
  X,
} from 'lucide-react';

export function StatCard({ icon: Icon, value, label, accent = 'purple', trendText = null, trendPositive = true }) {
  const palette = {
    purple: { bg: 'rgba(108, 92, 231, 0.12)', fg: '#6C5CE7' },
    green: { bg: 'rgba(34, 181, 115, 0.12)', fg: '#22B573' },
    amber: { bg: 'rgba(245, 166, 35, 0.14)', fg: '#F5A623' },
    blue: { bg: 'rgba(76, 139, 245, 0.12)', fg: '#4C8BF5' },
    rose: { bg: 'rgba(232, 93, 117, 0.12)', fg: '#E85D75' },
    indigo: { bg: 'rgba(85, 68, 201, 0.12)', fg: '#5544C9' },
  }[accent] || { bg: 'rgba(108, 92, 231, 0.12)', fg: '#6C5CE7' };

  return (
    <div className="jobick-card p-5 flex items-start justify-between gap-3 transition-transform duration-150 hover:-translate-y-0.5">
      <div className="min-w-0">
        <p className="text-xs font-medium text-[var(--text-secondary)] truncate">{label}</p>
        <div className="text-2xl font-extrabold text-[var(--text-main)] mt-1.5 tracking-tight">{value}</div>
        {trendText && (
          <div
            className="inline-flex items-center gap-1 text-[11px] font-semibold mt-2"
            style={{ color: trendPositive ? '#22B573' : '#7B8190' }}
          >
            <TrendingUp className="w-3 h-3" />
            <span>{trendText}</span>
          </div>
        )}
      </div>
      <div
        className="w-11 h-11 rounded-2xl flex items-center justify-center shrink-0"
        style={{ backgroundColor: palette.bg, color: palette.fg }}
      >
        <Icon className="w-5 h-5" />
      </div>
    </div>
  );
}

export function StatusBadge({ status }) {
  const s = (status || '').toLowerCase();
  let bg = 'rgba(123, 129, 144, 0.12)';
  let fg = '#7B8190';

  if (
    s === 'connected' ||
    s === 'accessible' ||
    s.startsWith('public discovery') ||
    s === 'granted' ||
    s === 'configured' ||
    s.startsWith('connected (') ||
    s.includes('healthy') ||
    s.includes('cloud https') ||
    s.includes('ready for activation') ||
    s.includes('last run succeeded') ||
    s.includes('ready (idle)') ||
    s.includes('gate ready') ||
    s.includes('approved') ||
    s.includes('offer') ||
    s === 'success' ||
    s.includes('active') ||
    s.includes('excellent') ||
    s.includes('sent')
  ) {
    bg = 'rgba(34, 181, 115, 0.13)';
    fg = '#22B573';
  } else if (
    s.includes('restricted') ||
    s.includes('identity connected') ||
    s.includes('reconnection') ||
    s.includes('pending') ||
    s.includes('standby') ||
    s.includes('not deployed') ||
    s.includes('paused') ||
    s.includes('warning') ||
    s.includes('potential') ||
    s.includes('required')
  ) {
    bg = 'rgba(245, 166, 35, 0.15)';
    fg = '#D98A0C';
  } else if (
    s.includes('error') ||
    s.includes('reject') ||
    s.includes('fail') ||
    s.includes('do not') ||
    s.includes('missing') ||
    s.includes('stop') ||
    s === 'not granted' ||
    s === 'not configured'
  ) {
    bg = 'rgba(232, 93, 117, 0.13)';
    fg = '#E85D75';
  } else if (
    s === 'connecting' ||
    s.includes('interview') ||
    s.includes('analysed') ||
    s.includes('submitted') ||
    s.includes('contacted') ||
    s.includes('strong')
  ) {
    bg = 'rgba(108, 92, 231, 0.12)';
    fg = '#6C5CE7';
  } else if (s === 'not connected' || s === 'disconnected' || s.includes('unavailable')) {
    bg = 'rgba(123, 129, 144, 0.14)';
    fg = '#64748B';
  } else if (s.includes('new') || s.includes('draft') || s.includes('info')) {
    bg = 'rgba(76, 139, 245, 0.13)';
    fg = '#4C8BF5';
  }

  return (
    <span
      className="inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-semibold whitespace-nowrap"
      style={{ backgroundColor: bg, color: fg }}
    >
      {status || 'Unknown'}
    </span>
  );
}

export function MatchScoreIndicator({ match, size = 'md' }) {
  if (!match) {
    return (
      <span className="text-xs font-medium text-[var(--text-secondary)]">Not Analysed</span>
    );
  }
  const score = Number(match.best_score || 0);
  const color = score >= 90 ? '#22B573' : score >= 80 ? '#6C5CE7' : score >= 70 ? '#F5A623' : '#E85D75';
  const radius = size === 'sm' ? 14 : 18;
  const circ = 2 * Math.PI * radius;
  const offset = circ - (Math.min(100, Math.max(0, score)) / 100) * circ;
  const box = size === 'sm' ? 36 : 44;

  return (
    <div className="inline-flex items-center gap-2.5">
      <div className="relative flex items-center justify-center shrink-0" style={{ width: box, height: box }}>
        <svg width={box} height={box} className="-rotate-90">
          <circle
            cx={box / 2}
            cy={box / 2}
            r={radius}
            fill="none"
            stroke="var(--border-color)"
            strokeWidth="3.5"
          />
          <circle
            cx={box / 2}
            cy={box / 2}
            r={radius}
            fill="none"
            stroke={color}
            strokeWidth="3.5"
            strokeDasharray={circ}
            strokeDashoffset={offset}
            strokeLinecap="round"
          />
        </svg>
        <span className="absolute text-[10px] font-bold text-[var(--text-main)]">{score}%</span>
      </div>
      {size !== 'sm' && (
        <div className="leading-tight">
          <div className="text-xs font-semibold text-[var(--text-main)]">{match.classification}</div>
          <div className="text-[11px] text-[var(--text-secondary)]">{match.recommended_profile}</div>
        </div>
      )}
    </div>
  );
}

export function CompanyAvatar({ name }) {
  const initials = (name || 'CO')
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() || '')
    .join('') || 'CO';
  const colors = ['#6C5CE7', '#4C8BF5', '#22B573', '#F5A623', '#E85D75'];
  const idx = (name || '').split('').reduce((a, c) => a + c.charCodeAt(0), 0) % colors.length;
  const fg = colors[idx];
  return (
    <div
      className="w-11 h-11 rounded-xl flex items-center justify-center font-bold text-sm shrink-0 border"
      style={{
        backgroundColor: `${fg}18`,
        color: fg,
        borderColor: `${fg}30`,
      }}
    >
      {initials}
    </div>
  );
}

export function JobCard({ job, isSaved, onToggleSave, onViewDetails, onPrepare }) {
  const workMode = job.is_remote_eligible ? 'Remote Eligible' : 'On-site / Hybrid';
  const posted = job.discovered_at ? new Date(job.discovered_at).toLocaleDateString() : 'Unknown';

  return (
    <div className="jobick-card p-5 flex flex-col justify-between gap-4 hover:border-[#6C5CE7]/40 transition-colors">
      <div className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3 min-w-0">
            <CompanyAvatar name={job.company} />
            <div className="min-w-0">
              <button
                onClick={() => onViewDetails(job)}
                className="text-sm font-bold text-[var(--text-main)] hover:text-[#6C5CE7] text-left truncate block w-full cursor-pointer"
              >
                {job.title}
              </button>
              <p className="text-xs font-medium text-[var(--text-secondary)] truncate">
                {job.company} • <span className="font-mono text-[11px]">{job.job_id}</span>
              </p>
            </div>
          </div>
          <button
            onClick={() => onToggleSave(job.job_id)}
            title={isSaved ? 'Remove from Saved Jobs' : 'Add to Saved Jobs'}
            className={`p-2 rounded-xl border transition-colors cursor-pointer ${
              isSaved
                ? 'bg-[#6C5CE7]/10 border-[#6C5CE7]/40 text-[#6C5CE7]'
                : 'bg-[var(--bg-muted)] border-[var(--border-color)] text-[var(--text-secondary)] hover:text-[#6C5CE7]'
            }`}
          >
            <Bookmark className="w-4 h-4" fill={isSaved ? 'currentColor' : 'none'} />
          </button>
        </div>

        <div className="flex flex-wrap gap-2 text-[11px] text-[var(--text-secondary)]">
          <span className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-[var(--bg-muted)] border border-[var(--border-color)]">
            <MapPin className="w-3 h-3 text-[#6C5CE7]" /> {job.normalized_city}
          </span>
          <span className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-[var(--bg-muted)] border border-[var(--border-color)]">
            <Briefcase className="w-3 h-3 text-[#4C8BF5]" /> {workMode}
          </span>
          <span className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-[var(--bg-muted)] border border-[var(--border-color)]">
            Exp: {job.experience_required}
          </span>
          {job.salary_text && job.salary_text !== 'Not disclosed' && (
            <span className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-[var(--bg-muted)] border border-[var(--border-color)] font-semibold text-[#22B573]">
              {job.salary_text}
            </span>
          )}
        </div>

        <div className="flex items-center justify-between gap-3 pt-1">
          <MatchScoreIndicator match={job.match} />
          <div className="text-right space-y-1">
            <StatusBadge status={job.status} />
            <div className="text-[11px] text-[var(--text-secondary)] flex items-center justify-end gap-1">
              <Calendar className="w-3 h-3" /> {posted} • {job.source}
            </div>
          </div>
        </div>
      </div>

      <div className="pt-3 border-t border-[var(--border-color)] flex flex-wrap items-center gap-2">
        <a
          href={job.original_url}
          target="_blank"
          rel="noreferrer"
          className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1.5"
        >
          <ExternalLink className="w-3.5 h-3.5" /> View Job
        </a>
        <button
          onClick={() => onViewDetails(job)}
          className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] hover:bg-[var(--bg-hover)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1.5 cursor-pointer"
        >
          <Eye className="w-3.5 h-3.5" /> View Details
        </button>
        {!job.application && (
          <button
            onClick={() => onPrepare(job.job_id)}
            className="h-9 px-3.5 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] text-xs font-semibold text-white inline-flex items-center gap-1.5 ml-auto cursor-pointer"
          >
            <FilePlus2 className="w-3.5 h-3.5" /> Prepare Application
          </button>
        )}
      </div>
    </div>
  );
}

export function SearchField({ value, onChange, placeholder = 'Search...', className = '' }) {
  return (
    <div className={`relative ${className}`}>
      <Search className="w-4 h-4 text-[var(--text-secondary)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="jobick-input w-full h-10 pl-9 pr-3 text-xs"
      />
    </div>
  );
}

export function FilterDropdown({ value, onChange, options, className = '' }) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className={`jobick-input h-10 px-3 text-xs font-medium cursor-pointer ${className}`}
    >
      {options.map((opt) => (
        <option key={opt.value} value={opt.value}>
          {opt.label}
        </option>
      ))}
    </select>
  );
}

export function EmptyState({ icon: Icon, title, description, action = null }) {
  return (
    <div className="jobick-card p-10 text-center flex flex-col items-center justify-center gap-3">
      <div
        className="w-12 h-12 rounded-2xl flex items-center justify-center"
        style={{ backgroundColor: 'var(--primary-soft)', color: 'var(--primary)' }}
      >
        <Icon className="w-6 h-6" />
      </div>
      <div className="text-sm font-bold text-[var(--text-main)]">{title}</div>
      <p className="text-xs text-[var(--text-secondary)] max-w-md">{description}</p>
      {action}
    </div>
  );
}

export function LoadingSkeleton({ rows = 3 }) {
  return (
    <div className="space-y-3 animate-pulse">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="jobick-card p-5 h-20 bg-[var(--bg-muted)]" />
      ))}
    </div>
  );
}

export function TabsBar({ tabs, activeTab, onChange }) {
  return (
    <div className="inline-flex flex-wrap gap-1 p-1 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
      {tabs.map((t) => {
        const active = activeTab === t.id;
        return (
          <button
            key={t.id}
            onClick={() => onChange(t.id)}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
              active
                ? 'bg-[#6C5CE7] text-white shadow-sm'
                : 'text-[var(--text-secondary)] hover:text-[var(--text-main)]'
            }`}
          >
            {t.label}
          </button>
        );
      })}
    </div>
  );
}

export function SideDrawer({ open, title, subtitle, onClose, children }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-[2px]">
      <div className="w-full max-w-xl h-full bg-[var(--bg-card)] border-l border-[var(--border-color)] shadow-2xl flex flex-col">
        <div className="p-5 border-b border-[var(--border-color)] flex items-start justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-[var(--text-main)]">{title}</h3>
            {subtitle && <p className="text-xs text-[var(--text-secondary)] mt-0.5">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-xl hover:bg-[var(--bg-hover)] text-[var(--text-secondary)] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}

export function ModalDialog({ open, title, onClose, maxWidth = 'max-w-3xl', children }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[2px] flex items-center justify-center p-4">
      <div className={`jobick-card w-full ${maxWidth} max-h-[92vh] flex flex-col overflow-hidden`}>
        <div className="p-5 border-b border-[var(--border-color)] flex items-center justify-between gap-3">
          <h3 className="text-base font-bold text-[var(--text-main)]">{title}</h3>
          <button
            onClick={onClose}
            className="p-2 rounded-xl hover:bg-[var(--bg-hover)] text-[var(--text-secondary)] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}

export function ConfirmDialog({ open, title, message, confirmLabel = 'Confirm', danger = false, onCancel, onConfirm }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[2px] flex items-center justify-center p-4">
      <div className="jobick-card w-full max-w-md p-6 space-y-4">
        <h3 className="text-base font-bold text-[var(--text-main)]">{title}</h3>
        <p className="text-xs text-[var(--text-secondary)] leading-relaxed">{message}</p>
        <div className="flex justify-end gap-2 pt-2">
          <button
            onClick={onCancel}
            className="h-9 px-4 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] cursor-pointer"
          >
            Cancel
          </button>
          <button
            onClick={onConfirm}
            className={`h-9 px-4 rounded-xl text-xs font-semibold text-white cursor-pointer ${
              danger ? 'bg-[#E85D75] hover:opacity-90' : 'bg-[#6C5CE7] hover:bg-[#5544C9]'
            }`}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
