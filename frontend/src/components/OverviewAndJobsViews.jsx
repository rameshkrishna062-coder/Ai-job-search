import React, { useMemo, useState } from 'react';
import {
  Activity,
  Award,
  Bookmark,
  Briefcase,
  Calendar,
  CheckCircle2,
  Clock,
  ExternalLink,
  Eye,
  FileCheck2,
  FilePlus2,
  LayoutGrid,
  List,
  Plus,
  RefreshCw,
  Send,
  Sparkles,
  XCircle,
} from 'lucide-react';
import AnalyticsCharts from './AnalyticsCharts';
import MasterControlBanner from './MasterControlBanner';
import {
  CompanyAvatar,
  EmptyState,
  FilterDropdown,
  JobCard,
  LoadingSkeleton,
  MatchScoreIndicator,
  SearchField,
  StatCard,
  StatusBadge,
} from './ui';

export function OverviewView({
  overview,
  monitoring,
  masterControl,
  jobs,
  savedJobIds,
  notifications,
  loading,
  busy,
  onToggleSave,
  onRunDiscovery,
  onOpenJob,
  onPrepare,
  onRefresh,
  onOpenConfig,
  onNavigate,
  notify,
}) {
  const [dateRange, setDateRange] = useState('all');
  const [sourceFilter, setSourceFilter] = useState('All');
  const [viewMode, setViewMode] = useState('grid');

  const scopedJobs = useMemo(() => {
    const now = Date.now();
    return jobs.filter((j) => {
      if (sourceFilter !== 'All' && j.source !== sourceFilter) return false;
      if (dateRange === 'all' || !j.discovered_at) return true;
      const ageDays = (now - new Date(j.discovered_at).getTime()) / (1000 * 60 * 60 * 24);
      if (dateRange === 'today') return ageDays <= 1;
      if (dateRange === '7d') return ageDays <= 7;
      if (dateRange === '30d') return ageDays <= 30;
      return true;
    });
  }, [jobs, dateRange, sourceFilter]);

  const highMatchCount = scopedJobs.filter((j) => (j.match?.best_score || 0) >= 80).length;
  const preparedCount = scopedJobs.filter((j) => Boolean(j.application)).length;
  const pendingCount = scopedJobs.filter((j) => j.status === 'Approval Pending').length;
  const submittedCount = scopedJobs.filter((j) => j.status === 'Application Submitted').length;
  const interviewCount = scopedJobs.filter((j) => j.status === 'Interview Scheduled').length;

  const pctOfTotal = (count) =>
    scopedJobs.length > 0 ? `${Math.round((count / scopedJobs.length) * 100)}% of tracked` : null;

  const extraMetrics = [
    { label: 'Total Job Sources', value: overview.total_job_sources ?? 10 },
    { label: 'LinkedIn Job Posts Found', value: overview.linkedin_job_posts_found ?? 0 },
    { label: 'Individual Posters Identified', value: overview.individual_posters_identified ?? 0 },
    { label: 'Recruiters Identified', value: overview.recruiters_identified ?? 0 },
    { label: 'DMs Prepared / Approved', value: `${overview.dms_prepared ?? 0} / ${overview.dms_approved ?? 0}` },
    { label: 'Naukri Applications', value: overview.naukri_applications ?? 0 },
    { label: 'Company Website Apps', value: overview.company_website_applications ?? 0 },
  ];

  return (
    <div className="space-y-6">
      {/* Welcome Header + Date & Source Filters */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-extrabold text-[var(--text-main)] tracking-tight">
            Welcome back, Ramesh
          </h2>
          <p className="text-xs text-[var(--text-secondary)] mt-1">
            Manage your job discoveries, applications and recruiter connections from one place.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <FilterDropdown
            value={dateRange}
            onChange={setDateRange}
            options={[
              { value: 'all', label: 'All Dates' },
              { value: 'today', label: 'Last 24 Hours' },
              { value: '7d', label: 'Last 7 Days' },
              { value: '30d', label: 'Last 30 Days' },
            ]}
          />
          <FilterDropdown
            value={sourceFilter}
            onChange={setSourceFilter}
            options={[
              { value: 'All', label: 'All 11 Sources' },
              { value: 'LinkedIn', label: 'LinkedIn' },
              { value: 'Naukri', label: 'Naukri' },
              { value: 'Foundit', label: 'Foundit' },
              { value: 'Indeed', label: 'Indeed' },
              { value: 'Instahyre', label: 'Instahyre' },
              { value: 'Cutshort', label: 'Cutshort' },
              { value: 'Wellfound', label: 'Wellfound' },
              { value: 'Hirist', label: 'Hirist' },
              { value: 'Glassdoor', label: 'Glassdoor' },
              { value: 'Company Careers', label: 'Company Careers' },
              { value: 'Firecrawl', label: 'Firecrawl' },
            ]}
          />
        </div>
      </div>

      {/* 6 Statistics Metric Cards */}
      {loading ? (
        <LoadingSkeleton rows={2} />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
          <StatCard
            icon={Briefcase}
            value={scopedJobs.length}
            label="Total Jobs Found"
            accent="purple"
            trendText={overview.jobs_found_today ? `+${overview.jobs_found_today} today` : 'Standby baseline'}
            trendPositive={overview.jobs_found_today > 0}
          />
          <StatCard
            icon={Sparkles}
            value={highMatchCount}
            label="High Match Jobs"
            accent="green"
            trendText={pctOfTotal(highMatchCount) || '80%+ match tier'}
          />
          <StatCard
            icon={FileCheck2}
            value={preparedCount}
            label="Applications Prepared"
            accent="blue"
            trendText={pctOfTotal(preparedCount) || 'Ready for review'}
          />
          <StatCard
            icon={Clock}
            value={pendingCount}
            label="Pending Approval"
            accent="amber"
            trendText={pendingCount > 0 ? 'Action needed' : 'Queue clear'}
            trendPositive={pendingCount === 0}
          />
          <StatCard
            icon={Send}
            value={submittedCount}
            label="Applications Submitted"
            accent="indigo"
            trendText={pctOfTotal(submittedCount) || 'Approval gated'}
          />
          <StatCard
            icon={Award}
            value={interviewCount}
            label="Interviews Scheduled"
            accent="rose"
            trendText={interviewCount > 0 ? 'Active pipeline' : 'Awaiting interviews'}
            trendPositive={interviewCount > 0}
          />
        </div>
      )}

      {/* Live Job Monitoring & Master Control Card */}
      <MasterControlBanner
        masterControl={masterControl}
        monitoring={monitoring}
        overview={overview}
        onRefresh={onRefresh}
        onOpenConfig={onOpenConfig}
        notify={notify}
      />

      {/* Upgrade Discovery & Outreach Metrics Strip (Live DB Counts) */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
        {extraMetrics.map((m) => (
          <div key={m.label} className="jobick-card p-3.5">
            <div className="text-[11px] font-medium text-[var(--text-secondary)] truncate">{m.label}</div>
            <div className="text-lg font-extrabold text-[var(--text-main)] mt-1">{m.value}</div>
          </div>
        ))}
      </div>

      {/* Job Search Analytics (3 Charts) */}
      <AnalyticsCharts jobs={scopedJobs} overview={overview} />

      {/* Recent Job Opportunities + Activity Feed */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="xl:col-span-2 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold text-[var(--text-main)]">Recent Job Opportunities</h3>
              <p className="text-xs text-[var(--text-secondary)]">
                Bangalore & Chennai design opportunities matching your portfolio
              </p>
            </div>
            <div className="flex items-center gap-2">
              <div className="inline-flex rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] p-1">
                <button
                  onClick={() => setViewMode('grid')}
                  title="Grid View"
                  className={`p-1.5 rounded-lg cursor-pointer ${
                    viewMode === 'grid' ? 'bg-[#6C5CE7] text-white' : 'text-[var(--text-secondary)]'
                  }`}
                >
                  <LayoutGrid className="w-3.5 h-3.5" />
                </button>
                <button
                  onClick={() => setViewMode('list')}
                  title="List View"
                  className={`p-1.5 rounded-lg cursor-pointer ${
                    viewMode === 'list' ? 'bg-[#6C5CE7] text-white' : 'text-[var(--text-secondary)]'
                  }`}
                >
                  <List className="w-3.5 h-3.5" />
                </button>
              </div>
              <button
                onClick={() => onNavigate('all-jobs')}
                className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] text-xs font-semibold text-[#6C5CE7] hover:bg-[var(--bg-hover)] cursor-pointer"
              >
                View All
              </button>
            </div>
          </div>

          {scopedJobs.length === 0 ? (
            <EmptyState
              icon={Briefcase}
              title="No Jobs Discovered Yet (Standby Mode)"
              description="Automation is currently in STANDBY – AUTOMATION NOT STARTED. Once you upload your resumes and activate automation—or import an alert/job URL—qualifying Bangalore & Chennai roles will appear here."
              action={
                <button
                  onClick={() => onNavigate('all-jobs')}
                  className="h-9 px-4 rounded-xl bg-[#6C5CE7] text-xs font-semibold text-white cursor-pointer"
                >
                  Open All Jobs / Import URL
                </button>
              }
            />
          ) : viewMode === 'grid' ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {scopedJobs.slice(0, 4).map((j) => (
                <JobCard
                  key={j.job_id}
                  job={j}
                  isSaved={savedJobIds.includes(j.job_id)}
                  onToggleSave={onToggleSave}
                  onViewDetails={onOpenJob}
                  onPrepare={onPrepare}
                />
              ))}
            </div>
          ) : (
            <div className="jobick-card overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--border-color)] text-[11px] uppercase text-[var(--text-secondary)]">
                    <th className="p-3.5">Role</th>
                    <th className="p-3.5">Location</th>
                    <th className="p-3.5">Match</th>
                    <th className="p-3.5">Status</th>
                    <th className="p-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-color)]">
                  {scopedJobs.slice(0, 6).map((j) => (
                    <tr key={j.job_id} className="hover:bg-[var(--bg-hover)]">
                      <td className="p-3.5">
                        <div className="font-bold text-[var(--text-main)]">{j.title}</div>
                        <div className="text-[11px] text-[var(--text-secondary)]">{j.company} • {j.source}</div>
                      </td>
                      <td className="p-3.5 text-[var(--text-main)]">{j.normalized_city}</td>
                      <td className="p-3.5"><MatchScoreIndicator match={j.match} size="sm" /></td>
                      <td className="p-3.5"><StatusBadge status={j.status} /></td>
                      <td className="p-3.5 text-right">
                        <button
                          onClick={() => onOpenJob(j)}
                          className="h-8 px-3 rounded-lg bg-[#6C5CE7]/10 text-[#6C5CE7] font-semibold text-xs cursor-pointer"
                        >
                          Details
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Notifications & Activity Feed */}
        <div className="jobick-card p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-sm font-bold text-[var(--text-main)]">Activity & Notifications</h3>
                <p className="text-[11px] text-[var(--text-secondary)]">Real database & monitoring events</p>
              </div>
              <Activity className="w-4 h-4 text-[#6C5CE7]" />
            </div>

            {notifications.length === 0 ? (
              <div className="py-10 text-center text-xs text-[var(--text-secondary)]">
                No activity recorded yet. System is idle in STANDBY MODE.
              </div>
            ) : (
              <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
                {notifications.slice(0, 8).map((n) => (
                  <div
                    key={n.id}
                    className="p-3 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[var(--text-main)] truncate">{n.title}</span>
                      <StatusBadge status={n.status} />
                    </div>
                    <p className="text-[11px] text-[var(--text-secondary)] truncate">{n.detail}</p>
                    <div className="text-[10px] text-[var(--text-secondary)] flex items-center gap-1">
                      <Calendar className="w-3 h-3" />
                      {n.timestamp ? new Date(n.timestamp).toLocaleString() : ''}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
          <button
            onClick={() => onNavigate('logs')}
            className="mt-4 w-full h-9 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] text-xs font-semibold text-[var(--text-main)] cursor-pointer"
          >
            View Monitoring Logs
          </button>
        </div>
      </div>
    </div>
  );
}

export function JobsDirectoryView({
  title,
  subtitle,
  sourceFilter = 'All',
  jobs,
  savedJobIds,
  masterControl,
  externalSearch = '',
  onToggleSave,
  onOpenJob,
  onOpenImport,
  onRunSource,
  onPrepare,
  onDecide,
  busy,
}) {
  const [search, setSearch] = useState(externalSearch);
  const [city, setCity] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');
  const [minScore, setMinScore] = useState('0');
  const [sortBy, setSortBy] = useState('score');
  const [onlySaved, setOnlySaved] = useState(false);
  const [viewMode, setViewMode] = useState('table');
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const isStandby = !masterControl || masterControl.system_mode !== 'active';

  const filtered = useMemo(() => {
    const query = (search || externalSearch || '').trim().toLowerCase();
    return jobs
      .filter((j) => (sourceFilter === 'All' ? true : j.source === sourceFilter))
      .filter((j) => (city === 'All' ? true : j.normalized_city === city))
      .filter((j) => (statusFilter === 'All' ? true : j.status === statusFilter))
      .filter((j) => (Number(minScore) > 0 ? (j.match?.best_score || 0) >= Number(minScore) : true))
      .filter((j) => (onlySaved ? savedJobIds.includes(j.job_id) : true))
      .filter((j) => {
        if (!query) return true;
        return (
          j.title.toLowerCase().includes(query) ||
          j.company.toLowerCase().includes(query) ||
          j.job_id.toLowerCase().includes(query) ||
          j.location.toLowerCase().includes(query)
        );
      })
      .sort((a, b) => {
        if (sortBy === 'score') return (b.match?.best_score || 0) - (a.match?.best_score || 0);
        return (b.discovered_at || '').localeCompare(a.discovered_at || '');
      });
  }, [jobs, sourceFilter, city, statusFilter, minScore, onlySaved, savedJobIds, search, externalSearch, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-[var(--text-main)]">{title}</h2>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            {subtitle || 'Strictly filtered to Bangalore & Chennai • Click any role to inspect AI match & outreach'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] p-1">
            <button
              onClick={() => setViewMode('grid')}
              className={`p-1.5 rounded-lg cursor-pointer ${viewMode === 'grid' ? 'bg-[#6C5CE7] text-white' : 'text-[var(--text-secondary)]'}`}
            >
              <LayoutGrid className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setViewMode('table')}
              className={`p-1.5 rounded-lg cursor-pointer ${viewMode === 'table' ? 'bg-[#6C5CE7] text-white' : 'text-[var(--text-secondary)]'}`}
            >
              <List className="w-3.5 h-3.5" />
            </button>
          </div>

          <button
            onClick={() => onOpenImport(sourceFilter !== 'All' ? sourceFilter : 'LinkedIn')}
            className="h-9 px-3.5 rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] hover:bg-[var(--bg-hover)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1.5 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5 text-[#6C5CE7]" /> Import Alert / URL
          </button>

          {sourceFilter !== 'All' && (
            <button
              disabled={busy || isStandby}
              title={isStandby ? 'Disabled in STANDBY MODE' : `Scan ${sourceFilter}`}
              onClick={() => onRunSource([sourceFilter])}
              className="h-9 px-3.5 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] disabled:bg-[var(--bg-muted)] disabled:text-[var(--text-secondary)] disabled:border disabled:border-[var(--border-color)] disabled:cursor-not-allowed text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} />
              {isStandby ? 'Standby Mode' : `Scan ${sourceFilter}`}
            </button>
          )}
        </div>
      </div>

      {/* Filters Toolbar */}
      <div className="jobick-card p-3.5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5">
        <SearchField
          value={search}
          onChange={(v) => { setSearch(v); setPage(1); }}
          placeholder="Search title, company, ID..."
        />
        <FilterDropdown
          value={city}
          onChange={(v) => { setCity(v); setPage(1); }}
          options={[
            { value: 'All', label: 'All Target Cities' },
            { value: 'Bangalore', label: 'Bangalore' },
            { value: 'Chennai', label: 'Chennai' },
          ]}
        />
        <FilterDropdown
          value={statusFilter}
          onChange={(v) => { setStatusFilter(v); setPage(1); }}
          options={[
            { value: 'All', label: 'All Statuses' },
            { value: 'New Job', label: 'New Job' },
            { value: 'AI Analysed', label: 'AI Analysed' },
            { value: 'Approval Pending', label: 'Approval Pending' },
            { value: 'Approved', label: 'Approved' },
            { value: 'Application Submitted', label: 'Application Submitted' },
            { value: 'Interview Scheduled', label: 'Interview Scheduled' },
            { value: 'Rejected', label: 'Rejected' },
          ]}
        />
        <FilterDropdown
          value={minScore}
          onChange={(v) => { setMinScore(v); setPage(1); }}
          options={[
            { value: '0', label: 'Any Match Score' },
            { value: '70', label: '70%+ (Potential)' },
            { value: '80', label: '80%+ (Strong)' },
            { value: '90', label: '90%+ (Excellent)' },
          ]}
        />
        <FilterDropdown
          value={sortBy}
          onChange={setSortBy}
          options={[
            { value: 'score', label: 'Sort: Match Score' },
            { value: 'date', label: 'Sort: Most Recent' },
          ]}
        />
        <button
          onClick={() => { setOnlySaved(!onlySaved); setPage(1); }}
          className={`h-10 px-3 rounded-xl border text-xs font-semibold inline-flex items-center justify-center gap-1.5 cursor-pointer ${
            onlySaved
              ? 'bg-[#6C5CE7]/10 border-[#6C5CE7]/40 text-[#6C5CE7]'
              : 'bg-[var(--bg-muted)] border-[var(--border-color)] text-[var(--text-secondary)]'
          }`}
        >
          <Bookmark className="w-3.5 h-3.5" /> Saved Only ({savedJobIds.length})
        </button>
      </div>

      {/* Results */}
      {paged.length === 0 ? (
        <EmptyState
          icon={Briefcase}
          title={`No ${sourceFilter === 'All' ? '' : sourceFilter + ' '}Jobs Found`}
          description="System is in STANDBY MODE with zero live scraping. Import a job URL / alert email to test matching or wait until you explicitly activate live monitoring."
        />
      ) : viewMode === 'grid' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {paged.map((j) => (
            <JobCard
              key={j.job_id}
              job={j}
              isSaved={savedJobIds.includes(j.job_id)}
              onToggleSave={onToggleSave}
              onViewDetails={onOpenJob}
              onPrepare={onPrepare}
            />
          ))}
        </div>
      ) : (
        <div className="jobick-card overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-[var(--border-color)] text-[11px] uppercase text-[var(--text-secondary)]">
                <th className="p-4">Job & Company</th>
                <th className="p-4">Source</th>
                <th className="p-4">City</th>
                <th className="p-4">AI Match</th>
                <th className="p-4">Resume</th>
                <th className="p-4">Status</th>
                <th className="p-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-color)]">
              {paged.map((j) => (
                <tr key={j.job_id} className="hover:bg-[var(--bg-hover)]">
                  <td className="p-4">
                    <div className="flex items-center gap-3">
                      <CompanyAvatar name={j.company} />
                      <div>
                        <button
                          onClick={() => onOpenJob(j)}
                          className="font-bold text-[var(--text-main)] hover:text-[#6C5CE7] text-left cursor-pointer"
                        >
                          {j.title}
                        </button>
                        <div className="text-[11px] text-[var(--text-secondary)]">
                          {j.company} • {j.job_id} • {j.experience_required}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="p-4 text-[var(--text-main)] font-medium">{j.source}</td>
                  <td className="p-4 text-[var(--text-main)]">{j.normalized_city}</td>
                  <td className="p-4"><MatchScoreIndicator match={j.match} /></td>
                  <td className="p-4 text-[11px] font-semibold text-[var(--text-secondary)]">
                    {j.match?.recommended_profile || '—'}
                  </td>
                  <td className="p-4"><StatusBadge status={j.status} /></td>
                  <td className="p-4 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        onClick={() => onOpenJob(j)}
                        title="View Details"
                        className="p-2 rounded-lg border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] text-[var(--text-main)] cursor-pointer"
                      >
                        <Eye className="w-3.5 h-3.5" />
                      </button>
                      {!j.application && (
                        <button
                          onClick={() => onPrepare(j.job_id)}
                          title="Prepare Application"
                          className="h-8 px-2.5 rounded-lg bg-[#6C5CE7] hover:bg-[#5544C9] text-white text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer"
                        >
                          <FilePlus2 className="w-3.5 h-3.5" /> Prepare
                        </button>
                      )}
                      <button
                        onClick={() => onDecide(j.job_id, 'approve')}
                        title="Approve"
                        className="p-2 rounded-lg bg-[#22B573]/15 text-[#22B573] hover:bg-[#22B573]/25 cursor-pointer"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => onDecide(j.job_id, 'reject')}
                        title="Reject"
                        className="p-2 rounded-lg bg-[#E85D75]/15 text-[#E85D75] hover:bg-[#E85D75]/25 cursor-pointer"
                      >
                        <XCircle className="w-3.5 h-3.5" />
                      </button>
                      <a
                        href={j.original_url}
                        target="_blank"
                        rel="noreferrer"
                        title="View Job"
                        className="p-2 rounded-lg border border-[var(--border-color)] bg-[var(--bg-muted)] text-[var(--text-secondary)] hover:text-[var(--text-main)]"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
          <span>
            Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, filtered.length)} of {filtered.length}
          </span>
          <div className="flex gap-1.5">
            <button
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
              className="h-8 px-3 rounded-lg border border-[var(--border-color)] bg-[var(--bg-card)] disabled:opacity-40 cursor-pointer"
            >
              Prev
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage(page + 1)}
              className="h-8 px-3 rounded-lg border border-[var(--border-color)] bg-[var(--bg-card)] disabled:opacity-40 cursor-pointer"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
