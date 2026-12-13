import React, { useState } from 'react';
import { BarChart3, Globe, MapPin } from 'lucide-react';

export default function AnalyticsCharts({ jobs = [], overview = {} }) {
  const [hoveredStatus, setHoveredStatus] = useState(null);
  const [hoveredSource, setHoveredSource] = useState(null);

  const statusBuckets = [
    { label: 'New', count: jobs.filter((j) => j.status === 'New Job').length, color: '#4C8BF5' },
    { label: 'Analysed', count: jobs.filter((j) => j.status === 'AI Analysed').length, color: '#6C5CE7' },
    { label: 'Approval Pending', count: jobs.filter((j) => j.status === 'Approval Pending').length, color: '#F5A623' },
    {
      label: 'Applied',
      count: jobs.filter((j) => ['Approved', 'Application Submitted', 'Recruiter Contacted'].includes(j.status)).length,
      color: '#22B573',
    },
    {
      label: 'Interview',
      count: jobs.filter((j) => ['Interview Scheduled', 'Interview Completed', 'Offer Received'].includes(j.status)).length,
      color: '#5544C9',
    },
    { label: 'Rejected', count: jobs.filter((j) => ['Rejected', 'No Response'].includes(j.status)).length, color: '#E85D75' },
  ];
  const maxStatus = Math.max(1, ...statusBuckets.map((b) => b.count));

  const sourceColors = {
    LinkedIn: '#4C8BF5',
    Naukri: '#6C5CE7',
    Foundit: '#F5A623',
    Indeed: '#22B573',
    Instahyre: '#0EA5E9',
    Cutshort: '#8B5CF6',
    Wellfound: '#EC4899',
    Hirist: '#14B8A6',
    Glassdoor: '#10B981',
    'Company Careers': '#5544C9',
    Firecrawl: '#FF6B35',
  };
  const bySource = overview.jobs_by_source || Object.fromEntries(Object.keys(sourceColors).map((k) => [k, 0]));
  const sourceEntries = Object.entries(bySource).map(([name, count]) => ({
    name,
    count,
    color: sourceColors[name] || '#7B8190',
  }));
  const totalSources = sourceEntries.reduce((a, s) => a + s.count, 0);

  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  let cumulative = 0;
  const donutSegments =
    totalSources > 0
      ? sourceEntries
          .filter((s) => s.count > 0)
          .map((s) => {
            const pct = s.count / totalSources;
            const dash = pct * circumference;
            const seg = {
              ...s,
              pct: Math.round(pct * 100),
              dasharray: `${dash} ${circumference - dash}`,
              dashoffset: -cumulative,
            };
            cumulative += dash;
            return seg;
          })
      : [];

  const blrCount = overview.bangalore_opportunities || 0;
  const chnCount = overview.chennai_opportunities || 0;
  const totalCity = blrCount + chnCount;
  const blrPct = totalCity > 0 ? Math.round((blrCount / totalCity) * 100) : 0;
  const chnPct = totalCity > 0 ? Math.round((chnCount / totalCity) * 100) : 0;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
      <div className="jobick-card p-5 flex flex-col justify-between">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-bold text-[var(--text-main)]">Application Status</h3>
            <p className="text-[11px] text-[var(--text-secondary)]">Pipeline stages across all tracked roles</p>
          </div>
          <BarChart3 className="w-4 h-4 text-[#6C5CE7]" />
        </div>

        <div className="space-y-3">
          {statusBuckets.map((b) => {
            const widthPct = b.count === 0 ? 0 : Math.max(8, Math.round((b.count / maxStatus) * 100));
            return (
              <div
                key={b.label}
                onMouseEnter={() => setHoveredStatus(b)}
                onMouseLeave={() => setHoveredStatus(null)}
              >
                <div className="flex justify-between text-xs mb-1">
                  <span className="font-medium text-[var(--text-main)]">{b.label}</span>
                  <span className="font-bold text-[var(--text-main)]">{b.count}</span>
                </div>
                <div className="h-2.5 rounded-full bg-[var(--bg-muted)] overflow-hidden">
                  <div className="h-full rounded-full transition-all duration-300" style={{ width: `${widthPct}%`, backgroundColor: b.color }} />
                </div>
              </div>
            );
          })}
        </div>

        <div className="mt-4 pt-3 border-t border-[var(--border-color)] text-[11px] text-[var(--text-secondary)] flex items-center justify-between">
          <span>{hoveredStatus ? `${hoveredStatus.label}: ${hoveredStatus.count} job(s)` : `Total Tracked: ${jobs.length}`}</span>
          <span>Live DB Counts</span>
        </div>
      </div>

      <div className="jobick-card p-5 flex flex-col justify-between">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h3 className="text-sm font-bold text-[var(--text-main)]">Job Source Distribution (10 Portals)</h3>
            <p className="text-[11px] text-[var(--text-secondary)]">All authorised discovery channels</p>
          </div>
          <Globe className="w-4 h-4 text-[#4C8BF5]" />
        </div>

        <div className="flex items-center justify-center gap-5 my-2 flex-wrap">
          <div className="relative w-28 h-28 flex items-center justify-center shrink-0">
            <svg width="112" height="112" viewBox="0 0 128 128" className="-rotate-90">
              <circle cx="64" cy="64" r={radius} fill="none" stroke="var(--bg-muted)" strokeWidth="16" />
              {donutSegments.map((seg) => (
                <circle
                  key={seg.name}
                  cx="64"
                  cy="64"
                  r={radius}
                  fill="none"
                  stroke={seg.color}
                  strokeWidth="16"
                  strokeDasharray={seg.dasharray}
                  strokeDashoffset={seg.dashoffset}
                  onMouseEnter={() => setHoveredSource(seg)}
                  onMouseLeave={() => setHoveredSource(null)}
                  className="cursor-pointer transition-opacity hover:opacity-80"
                />
              ))}
            </svg>
            <div className="absolute text-center">
              <div className="text-base font-extrabold text-[var(--text-main)]">
                {hoveredSource ? hoveredSource.count : totalSources}
              </div>
              <div className="text-[10px] font-medium text-[var(--text-secondary)]">
                {hoveredSource ? `${hoveredSource.pct}%` : 'Jobs'}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 flex-1 min-w-44">
            {sourceEntries.map((s) => (
              <div key={s.name} className="flex items-center justify-between text-[11px]">
                <span className="flex items-center gap-1.5 text-[var(--text-main)] truncate">
                  <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: s.color }} />
                  <span className="truncate">{s.name}</span>
                </span>
                <span className="font-bold text-[var(--text-main)] ml-1">{s.count}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-3 pt-3 border-t border-[var(--border-color)] text-[11px] text-[var(--text-secondary)]">
          {hoveredSource ? `${hoveredSource.name}: ${hoveredSource.count} job(s) (${hoveredSource.pct}%)` : '10 configured job discovery sources'}
        </div>
      </div>

      <div className="jobick-card p-5 flex flex-col justify-between">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-bold text-[var(--text-main)]">Job Location Distribution</h3>
            <p className="text-[11px] text-[var(--text-secondary)]">Strictly Bangalore & Chennai only</p>
          </div>
          <MapPin className="w-4 h-4 text-[#22B573]" />
        </div>

        <div className="space-y-5 my-auto">
          <div>
            <div className="flex items-center justify-between text-xs mb-1.5">
              <span className="font-semibold text-[var(--text-main)]">Bangalore / Bengaluru</span>
              <span className="font-bold text-[#6C5CE7]">{blrCount} ({blrPct}%)</span>
            </div>
            <div className="h-4 rounded-xl bg-[var(--bg-muted)] overflow-hidden">
              <div className="h-full rounded-xl bg-[#6C5CE7] transition-all duration-300" style={{ width: `${blrPct}%` }} />
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between text-xs mb-1.5">
              <span className="font-semibold text-[var(--text-main)]">Chennai</span>
              <span className="font-bold text-[#22B573]">{chnCount} ({chnPct}%)</span>
            </div>
            <div className="h-4 rounded-xl bg-[var(--bg-muted)] overflow-hidden">
              <div className="h-full rounded-xl bg-[#22B573] transition-all duration-300" style={{ width: `${chnPct}%` }} />
            </div>
          </div>
        </div>

        <div className="mt-4 pt-3 border-t border-[var(--border-color)] text-[11px] text-[var(--text-secondary)] flex justify-between">
          <span>Out-of-target cities: Automatically rejected</span>
          <span className="font-semibold text-[var(--text-main)]">{totalCity} eligible</span>
        </div>
      </div>
    </div>
  );
}
