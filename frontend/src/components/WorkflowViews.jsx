import React, { useEffect, useMemo, useState } from 'react';
import {
  CalendarClock,
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  FileSpreadsheet,
  Linkedin,
  Mail,
  RefreshCw,
  Send,
  Terminal,
  Upload,
  Users,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import CandidateProfilesSection from './CandidateProfilesSection';
import ConnectedAccountsSection from './ConnectedAccountsSection';
import MasterControlBanner from './MasterControlBanner';
import {
  CompanyAvatar,
  EmptyState,
  FilterDropdown,
  MatchScoreIndicator,
  SearchField,
  SideDrawer,
  StatusBadge,
} from './ui';

const STATUS_OPTIONS = [
  'New Job',
  'AI Analysed',
  'Approval Pending',
  'Approved',
  'Application Submitted',
  'Recruiter Contacted',
  'Interview Scheduled',
  'Interview Completed',
  'Rejected',
  'No Response',
  'Offer Received',
];

export function MonitoringView({ masterControl, monitoring, overview, firecrawlStatus, onRefresh, onOpenConfig, notify }) {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-extrabold text-[var(--text-main)]">Live Job Monitoring</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
          Master control system, 24/7 Cloud Scheduler health, Firecrawl credits, and per-source connector status
        </p>
      </div>

      <MasterControlBanner
        masterControl={masterControl}
        monitoring={monitoring}
        overview={overview}
        onRefresh={onRefresh}
        onOpenConfig={onOpenConfig}
        notify={notify}
      />

      {monitoring?.worker_status && (
        <div className="jobick-card p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-[var(--text-main)]">Cloud Run Worker &amp; OAuth Redirect Architecture</h3>
            <StatusBadge status={monitoring.cloud_24x7_active ? 'Verified Active (24/7)' : 'Standby (Cloud Unverified)'} />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <div className="p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Discovery Worker State</div>
              <div className="font-bold text-[var(--text-main)] mt-1">{monitoring.worker_status.state}</div>
              <div className="text-[11px] text-[var(--text-secondary)] mt-0.5 truncate">
                {monitoring.worker_status.last_message || 'Triggered by Cloud Scheduler (/api/monitoring/cloud-tick) or Cloud Run Job (app.worker)'}
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Production Gmail OAuth Callback</div>
              <div className="font-mono text-[11px] text-[var(--text-main)] mt-1 break-all">
                {monitoring.oauth_redirect_uris?.gmail_production || 'Set PUBLIC_BASE_URL=https://...'}
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Production LinkedIn OAuth Callback</div>
              <div className="font-mono text-[11px] text-[var(--text-main)] mt-1 break-all">
                {monitoring.oauth_redirect_uris?.linkedin_production || 'Set PUBLIC_BASE_URL=https://...'}
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="jobick-card p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-[var(--text-main)]">Public Job Source Accessibility &amp; Statuses (`11` Sources)</h3>
          <span className="text-[11px] text-[var(--text-secondary)]">
            No login/CAPTCHA/OTP bypass • Shows accessible vs restricted portals honestly
          </span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {Object.entries(monitoring.source_connection_status || {}).map(([src, info]) => {
            const acc = monitoring.source_accessibility?.[src];
            return (
              <div
                key={src}
                className="p-4 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] flex items-start justify-between gap-3"
              >
                <div>
                  <div className="text-sm font-bold text-[var(--text-main)]">{src}</div>
                  <p className="text-xs text-[var(--text-secondary)] mt-1">{acc?.message || info.message}</p>
                  {(acc?.last_checked || info.last_run) && (
                    <div className="text-[11px] text-[var(--text-secondary)] mt-1">
                      Last checked: {new Date(acc?.last_checked || info.last_run).toLocaleString()}
                    </div>
                  )}
                </div>
                <div className="flex flex-col items-end gap-1 shrink-0">
                  <StatusBadge status={acc?.accessibility || info.status} />
                  <span className="text-[10px] text-[var(--text-secondary)]">{info.status}</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export function ApprovalQueueView({ jobs, connections = [], onOpenJob, onDecide, onNavigate, notify }) {
  const pendingJobs = jobs.filter(
    (j) => j.status === 'Approval Pending' || j.application?.approval_status === 'pending'
  );
  const liConn = connections.find((c) => c.portal_code === 'linkedin');
  const nkConn = connections.find((c) => c.portal_code === 'naukri');

  const copyDM = async (text) => {
    await navigator.clipboard.writeText(text || '');
    notify('LinkedIn message copied to clipboard.', 'success');
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-[var(--text-main)]">Application Approvals</h2>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Review tailored cover letters, form answers, LinkedIn DMs, and HR email drafts before approving
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-[var(--bg-card)] border border-[var(--border-color)]">
            LinkedIn: <StatusBadge status={liConn?.connection_status || 'Not Connected'} />
          </span>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-[var(--bg-card)] border border-[var(--border-color)]">
            Naukri: <StatusBadge status={nkConn?.connection_status || 'Not Connected'} />
          </span>
        </div>
      </div>

      {pendingJobs.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="No Applications Awaiting Approval"
          description="When qualifying roles are prepared (manually via 'Prepare Application' or after you activate automation), they appear here for your explicit review."
        />
      ) : (
        <div className="space-y-4">
          {pendingJobs.map((j) => {
            const answers = j.application?.form_answers || {};
            return (
              <div key={j.job_id} className="jobick-card p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="flex items-start gap-3">
                    <CompanyAvatar name={j.company} />
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="text-base font-extrabold text-[var(--text-main)]">{j.title}</h3>
                        <StatusBadge status={j.status} />
                      </div>
                      <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                        {j.company} • {j.normalized_city} • {j.source} • Recommended Resume:{' '}
                        <strong className="text-[#6C5CE7]">
                          {j.application?.selected_resume_filename || j.application?.selected_profile_code}
                        </strong>
                      </p>
                    </div>
                  </div>
                  <MatchScoreIndicator match={j.match} />
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 text-xs">
                  <div className="p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] space-y-1.5">
                    <div className="font-bold text-[var(--text-main)]">Cover Letter Preview</div>
                    <p className="text-[var(--text-secondary)] whitespace-pre-line line-clamp-6">
                      {j.application?.cover_letter || 'Not prepared'}
                    </p>
                    {Object.keys(answers).length > 0 && (
                      <div className="pt-2 border-t border-[var(--border-color)] text-[11px] text-[var(--text-secondary)]">
                        Form Answers: {answers.years_of_experience} • {answers.expected_ctc}
                      </div>
                    )}
                  </div>

                  <div className="p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] space-y-1.5">
                    <div className="font-bold text-[var(--text-main)]">LinkedIn DM Preview</div>
                    <p className="text-[var(--text-secondary)] whitespace-pre-line line-clamp-6">
                      {j.linkedin_dm?.message_body || 'Not generated'}
                    </p>
                  </div>

                  <div className="p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] space-y-1.5">
                    <div className="font-bold text-[var(--text-main)] flex items-center justify-between">
                      <span>Email Draft Preview</span>
                      <StatusBadge status={j.gmail_draft?.status || 'None'} />
                    </div>
                    <div className="text-[11px] font-semibold text-[var(--text-main)] truncate">
                      To: {j.gmail_draft?.to_email || 'No verified email found'}
                    </div>
                    <p className="text-[var(--text-secondary)] whitespace-pre-line line-clamp-5">
                      {j.gmail_draft?.body || 'Not generated'}
                    </p>
                  </div>
                </div>

                <div className="pt-3 border-t border-[var(--border-color)] flex flex-wrap items-center gap-2">
                  <button
                    onClick={() => onDecide(j.job_id, 'approve')}
                    className="h-9 px-3.5 rounded-xl bg-[#22B573] hover:opacity-90 text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Approve Application
                  </button>
                  <button
                    onClick={() => onDecide(j.job_id, 'reject')}
                    className="h-9 px-3.5 rounded-xl bg-[#E85D75] hover:opacity-90 text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Reject Application
                  </button>
                  <button
                    onClick={() => onOpenJob(j)}
                    className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] text-xs font-semibold text-[var(--text-main)] cursor-pointer"
                  >
                    Edit Draft
                  </button>
                  <a
                    href={j.original_url}
                    target="_blank"
                    rel="noreferrer"
                    className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1"
                  >
                    Open Original Job <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                  {j.linkedin_dm?.linkedin_url && (
                    <a
                      href={j.linkedin_dm.linkedin_url}
                      target="_blank"
                      rel="noreferrer"
                      className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[#4C8BF5] inline-flex items-center gap-1"
                    >
                      Open Recruiter Profile <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  )}
                  {j.linkedin_dm?.message_body && (
                    <button
                      onClick={() => copyDM(j.linkedin_dm.message_body)}
                      className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1 cursor-pointer"
                    >
                      <Copy className="w-3.5 h-3.5" /> Copy LinkedIn Message
                    </button>
                  )}
                  <button
                    onClick={() => onNavigate('gmail-drafts')}
                    className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[#6C5CE7] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Mail className="w-3.5 h-3.5" /> Open Gmail Draft
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function ApplicationTrackerView({ jobs, onOpenJob, onRefresh, notify }) {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [sortBy, setSortBy] = useState('date');
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return jobs
      .filter((j) => (statusFilter === 'All' ? true : j.status === statusFilter))
      .filter((j) =>
        !q ? true : j.company.toLowerCase().includes(q) || j.title.toLowerCase().includes(q) || j.job_id.toLowerCase().includes(q)
      )
      .sort((a, b) => {
        if (sortBy === 'score') return (b.match?.best_score || 0) - (a.match?.best_score || 0);
        return (b.discovered_at || '').localeCompare(a.discovered_at || '');
      });
  }, [jobs, statusFilter, search, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  const changeStatus = async (jobId, status) => {
    try {
      await api.updateJobStatus(jobId, status);
      notify(`Updated ${jobId} to '${status}' and synced Excel.`, 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-extrabold text-[var(--text-main)]">Application Tracker</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
          Full pipeline tracking synchronized with the Application Tracker worksheet
        </p>
      </div>

      <div className="jobick-card p-3.5 grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        <SearchField value={search} onChange={(v) => { setSearch(v); setPage(1); }} placeholder="Search company or position..." />
        <FilterDropdown
          value={statusFilter}
          onChange={(v) => { setStatusFilter(v); setPage(1); }}
          options={[{ value: 'All', label: 'All Statuses' }, ...STATUS_OPTIONS.map((s) => ({ value: s, label: s }))]}
        />
        <FilterDropdown
          value={sortBy}
          onChange={setSortBy}
          options={[
            { value: 'date', label: 'Sort: Application / Discovery Date' },
            { value: 'score', label: 'Sort: Match Score' },
          ]}
        />
      </div>

      {paged.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="No Tracked Applications Yet"
          description="Applications appear here as jobs are discovered, analyzed, and prepared."
        />
      ) : (
        <div className="jobick-card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border-color)] text-[11px] uppercase text-[var(--text-secondary)]">
                <th className="p-3.5">Company</th>
                <th className="p-3.5">Job Position</th>
                <th className="p-3.5">Location</th>
                <th className="p-3.5">Source</th>
                <th className="p-3.5">Match Score</th>
                <th className="p-3.5">Resume Version</th>
                <th className="p-3.5">Date</th>
                <th className="p-3.5">Current Status</th>
                <th className="p-3.5">Follow-up Date</th>
                <th className="p-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-color)]">
              {paged.map((j) => (
                <tr key={j.job_id} className="hover:bg-[var(--bg-hover)]">
                  <td className="p-3.5 font-bold text-[var(--text-main)]">{j.company}</td>
                  <td className="p-3.5 text-[var(--text-main)]">{j.title}</td>
                  <td className="p-3.5 text-[var(--text-secondary)]">{j.normalized_city}</td>
                  <td className="p-3.5 text-[var(--text-secondary)]">{j.source}</td>
                  <td className="p-3.5"><MatchScoreIndicator match={j.match} size="sm" /></td>
                  <td className="p-3.5 text-[11px] text-[var(--text-secondary)]">
                    {j.application?.selected_resume_filename || j.match?.recommended_profile || '—'}
                  </td>
                  <td className="p-3.5 text-[11px] text-[var(--text-secondary)]">
                    {(j.application?.submitted_at || j.discovered_at || '').slice(0, 10) || '—'}
                  </td>
                  <td className="p-3.5">
                    <select
                      value={j.status}
                      onChange={(e) => changeStatus(j.job_id, e.target.value)}
                      className="jobick-input h-8 px-2 text-[11px] font-semibold cursor-pointer"
                    >
                      {STATUS_OPTIONS.map((s) => (
                        <option key={s} value={s}>{s}</option>
                      ))}
                    </select>
                  </td>
                  <td className="p-3.5 text-[11px] text-[var(--text-secondary)]">
                    {j.application?.follow_up_date || 'Not set'}
                  </td>
                  <td className="p-3.5 text-right">
                    <button
                      onClick={() => onOpenJob(j)}
                      className="h-8 px-3 rounded-lg bg-[#6C5CE7]/10 text-[#6C5CE7] font-semibold cursor-pointer"
                    >
                      Open
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {totalPages > 1 && (
        <div className="flex justify-end gap-2 text-xs">
          <button disabled={page <= 1} onClick={() => setPage(page - 1)} className="h-8 px-3 rounded-lg border border-[var(--border-color)] cursor-pointer disabled:opacity-40">Prev</button>
          <span className="self-center text-[var(--text-secondary)]">Page {page} / {totalPages}</span>
          <button disabled={page >= totalPages} onClick={() => setPage(page + 1)} className="h-8 px-3 rounded-lg border border-[var(--border-color)] cursor-pointer disabled:opacity-40">Next</button>
        </div>
      )}
    </div>
  );
}

export function RecruitersView({ recruiters, dms, gmailDrafts, onRefresh, notify }) {
  const [name, setName] = useState('');
  const [company, setCompany] = useState('');
  const [email, setEmail] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [jobTitle, setJobTitle] = useState('');
  const [selectedRec, setSelectedRec] = useState(null);

  const dmByJob = Object.fromEntries((dms || []).map((d) => [d.job_id, d]));
  const emailByJob = Object.fromEntries((gmailDrafts || []).map((e) => [e.job_id, e]));

  const addRecruiter = async (e) => {
    e.preventDefault();
    try {
      await api.createRecruiter({
        name,
        company,
        email: email || null,
        linkedin_url: linkedinUrl || null,
        job_title: jobTitle,
      });
      setName(''); setCompany(''); setEmail(''); setLinkedinUrl(''); setJobTitle('');
      notify('Recruiter contact added and synced to Excel.', 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-extrabold text-[var(--text-main)]">Recruiter Contacts</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
          Legitimately sourced HR & talent contacts — never fabricated or guessed
        </p>
      </div>

      <form onSubmit={addRecruiter} className="jobick-card p-4 grid grid-cols-1 md:grid-cols-6 gap-2.5">
        <input required placeholder="Recruiter Name" value={name} onChange={(e) => setName(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
        <input required placeholder="Company" value={company} onChange={(e) => setCompany(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
        <input placeholder="Designation / Job" value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
        <input placeholder="Verified Email (optional)" value={email} onChange={(e) => setEmail(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
        <input placeholder="LinkedIn URL" value={linkedinUrl} onChange={(e) => setLinkedinUrl(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
        <button type="submit" className="h-10 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] text-xs font-semibold text-white cursor-pointer">
          Add Recruiter
        </button>
      </form>

      {recruiters.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No Recruiter Contacts Recorded Yet"
          description="Contacts appear automatically when legitimate recruiter information is found in job postings or added manually above."
        />
      ) : (
        <div className="jobick-card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border-color)] text-[11px] uppercase text-[var(--text-secondary)]">
                <th className="p-3.5">Recruiter Name</th>
                <th className="p-3.5">Company</th>
                <th className="p-3.5">Designation</th>
                <th className="p-3.5">LinkedIn Profile</th>
                <th className="p-3.5">Email Address</th>
                <th className="p-3.5">Related Job</th>
                <th className="p-3.5">DM Draft</th>
                <th className="p-3.5">Email Status</th>
                <th className="p-3.5">Last Contacted</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-color)]">
              {recruiters.map((r) => {
                const dm = dmByJob[r.job_id];
                const em = emailByJob[r.job_id];
                return (
                  <tr
                    key={r.recruiter_id}
                    onClick={() => setSelectedRec({ ...r, dm, em })}
                    className="hover:bg-[var(--bg-hover)] cursor-pointer"
                  >
                    <td className="p-3.5 font-bold text-[var(--text-main)]">{r.name}</td>
                    <td className="p-3.5 text-[var(--text-main)]">{r.company}</td>
                    <td className="p-3.5 text-[var(--text-secondary)]">{r.job_title || 'Talent / HR'}</td>
                    <td className="p-3.5" onClick={(e) => e.stopPropagation()}>
                      {r.linkedin_url ? (
                        <a href={r.linkedin_url} target="_blank" rel="noreferrer" className="text-[#4C8BF5] font-semibold hover:underline">
                          LinkedIn Profile
                        </a>
                      ) : (
                        <span className="text-[var(--text-secondary)]">Not listed</span>
                      )}
                    </td>
                    <td className="p-3.5 text-[var(--text-main)]">{r.email || 'Not provided'}</td>
                    <td className="p-3.5 font-mono text-[11px] text-[#6C5CE7]">{r.job_id || '—'}</td>
                    <td className="p-3.5"><StatusBadge status={dm?.status || 'None'} /></td>
                    <td className="p-3.5"><StatusBadge status={em?.status || r.outreach_status} /></td>
                    <td className="p-3.5 text-[11px] text-[var(--text-secondary)]">
                      {r.last_contacted_at ? new Date(r.last_contacted_at).toLocaleDateString() : 'Never'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <SideDrawer
        open={Boolean(selectedRec)}
        title={selectedRec?.name || 'Recruiter Details'}
        subtitle={`${selectedRec?.company || ''} • ${selectedRec?.job_title || ''}`}
        onClose={() => setSelectedRec(null)}
      >
        {selectedRec && (
          <div className="space-y-4 text-xs">
            <div className="p-4 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] space-y-2">
              <div><strong>Email:</strong> {selectedRec.email || 'Not legitimately disclosed (never guessed)'}</div>
              <div>
                <strong>LinkedIn:</strong>{' '}
                {selectedRec.linkedin_url ? (
                  <a href={selectedRec.linkedin_url} target="_blank" rel="noreferrer" className="text-[#4C8BF5] underline">
                    {selectedRec.linkedin_url}
                  </a>
                ) : (
                  'Not provided'
                )}
              </div>
              <div><strong>Source:</strong> {selectedRec.source}</div>
              <div><strong>Outreach Status:</strong> <StatusBadge status={selectedRec.outreach_status} /></div>
            </div>
            {selectedRec.dm && (
              <div className="p-4 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] space-y-2">
                <div className="font-bold text-[var(--text-main)]">LinkedIn DM Draft</div>
                <pre className="whitespace-pre-wrap font-sans text-[var(--text-secondary)]">
                  {selectedRec.dm.message_body}
                </pre>
              </div>
            )}
          </div>
        )}
      </SideDrawer>
    </div>
  );
}

export function FollowUpTrackerView({ jobs, onRefresh, notify }) {
  const [dates, setDates] = useState({});
  const tracked = jobs.filter((j) => Boolean(j.application));

  const saveFollowUp = async (jobId) => {
    const val = dates[jobId];
    if (!val) return;
    try {
      await api.decideApplication(jobId, { decision: 'approve', follow_up_date: val });
      notify(`Follow-up scheduled for ${val} and synced to Excel.`, 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-extrabold text-[var(--text-main)]">Follow-up Tracker</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
          Manage recruiter follow-up dates synchronized with the Follow-up Tracker worksheet
        </p>
      </div>

      {tracked.length === 0 ? (
        <EmptyState
          icon={CalendarClock}
          title="No Follow-ups Scheduled"
          description="Prepare or approve an application to schedule follow-up reminders."
        />
      ) : (
        <div className="jobick-card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border-color)] text-[11px] uppercase text-[var(--text-secondary)]">
                <th className="p-3.5">Job ID</th>
                <th className="p-3.5">Company & Role</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5">Follow-up Status</th>
                <th className="p-3.5">Follow-up Date</th>
                <th className="p-3.5 text-right">Save</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-color)]">
              {tracked.map((j) => (
                <tr key={j.job_id}>
                  <td className="p-3.5 font-mono text-[var(--text-main)]">{j.job_id}</td>
                  <td className="p-3.5">
                    <div className="font-bold text-[var(--text-main)]">{j.company}</div>
                    <div className="text-[11px] text-[var(--text-secondary)]">{j.title}</div>
                  </td>
                  <td className="p-3.5"><StatusBadge status={j.status} /></td>
                  <td className="p-3.5"><StatusBadge status={j.application?.follow_up_status || 'Not Scheduled'} /></td>
                  <td className="p-3.5">
                    <input
                      type="date"
                      value={dates[j.job_id] ?? j.application?.follow_up_date ?? ''}
                      onChange={(e) => setDates({ ...dates, [j.job_id]: e.target.value })}
                      className="jobick-input h-8 px-2 text-xs"
                    />
                  </td>
                  <td className="p-3.5 text-right">
                    <button
                      onClick={() => saveFollowUp(j.job_id)}
                      className="h-8 px-3 rounded-lg bg-[#6C5CE7] text-white font-semibold cursor-pointer"
                    >
                      Save Date
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function LinkedInDMsView({ dms, onRefresh, notify }) {
  const copyAndMark = async (dm) => {
    await navigator.clipboard.writeText(dm.message_body);
    await api.updateLinkedInDM(dm.job_id, { status: 'Copied' });
    notify(`Copied message for ${dm.recruiter_name}. Open LinkedIn manually to send.`, 'success');
    onRefresh();
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-extrabold text-[var(--text-main)]">LinkedIn DM Drafts</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
          Manual outreach only — zero prohibited LinkedIn bot automation
        </p>
      </div>

      {dms.length === 0 ? (
        <EmptyState
          icon={Linkedin}
          title="No LinkedIn DM Drafts Yet"
          description="Prepare an application on any job to generate a tailored recruiter DM draft."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {dms.map((dm) => (
            <div key={dm.job_id} className="jobick-card p-5 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-bold text-[var(--text-main)]">{dm.recruiter_name}</div>
                  <div className="text-xs text-[var(--text-secondary)]">{dm.company} • {dm.job_title} ({dm.job_id})</div>
                </div>
                <StatusBadge status={dm.status} />
              </div>
              <pre className="p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] text-xs text-[var(--text-main)] whitespace-pre-wrap font-sans">
                {dm.message_body}
              </pre>
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => copyAndMark(dm)}
                  className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <Copy className="w-3.5 h-3.5" /> Copy Message
                </button>
                {dm.linkedin_url && (
                  <a
                    href={dm.linkedin_url}
                    target="_blank"
                    rel="noreferrer"
                    className="h-9 px-3 rounded-xl bg-[#4C8BF5] text-xs font-semibold text-white inline-flex items-center gap-1.5"
                  >
                    <Linkedin className="w-3.5 h-3.5" /> Open Profile
                  </a>
                )}
                <button
                  onClick={async () => {
                    await api.updateLinkedInDM(dm.job_id, { status: 'Sent Manually' });
                    notify('Marked as Sent Manually', 'success');
                    onRefresh();
                  }}
                  className="h-9 px-3 rounded-xl bg-[#22B573] text-xs font-semibold text-white cursor-pointer"
                >
                  Mark Sent Manually
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function GmailDraftsView({ drafts, gmailStatus, onRefresh, notify }) {
  const [editingEmail, setEditingEmail] = useState({});

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-[var(--text-main)]">Email Drafts (Gmail API)</h2>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Gmail Status: {gmailStatus?.connected ? `Connected (${gmailStatus.account_email})` : 'Not Connected — Configure OAuth in Settings'}
          </p>
        </div>
      </div>

      {drafts.length === 0 ? (
        <EmptyState
          icon={Mail}
          title="No HR Email Drafts Prepared"
          description="Prepare an application on any job to generate a personalized HR email draft with resume attachment."
        />
      ) : (
        <div className="space-y-4">
          {drafts.map((d) => {
            const emailVal = editingEmail[d.job_id] !== undefined ? editingEmail[d.job_id] : (d.to_email || '');
            return (
              <div key={d.job_id} className="jobick-card p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-sm font-bold text-[var(--text-main)]">{d.subject}</div>
                    <div className="text-xs text-[var(--text-secondary)]">
                      {d.company} • {d.job_title} ({d.job_id}) • Attachment: {d.resume_filename || 'Upload PDF in Settings'}
                    </div>
                  </div>
                  <StatusBadge status={d.status} />
                </div>

                <div className="flex flex-wrap gap-2 items-center">
                  <input
                    type="email"
                    placeholder="Verified recruiter/HR email (never guessed)"
                    value={emailVal}
                    onChange={(e) => setEditingEmail({ ...editingEmail, [d.job_id]: e.target.value })}
                    className="jobick-input flex-1 min-w-64 h-9 px-3 text-xs"
                  />
                  <button
                    onClick={async () => {
                      await api.updateGmailDraft(d.job_id, { to_email: emailVal });
                      notify('Recipient email saved', 'success');
                      onRefresh();
                    }}
                    className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] cursor-pointer"
                  >
                    Save Email
                  </button>
                  <button
                    disabled={!emailVal}
                    onClick={async () => {
                      try {
                        await api.updateGmailDraft(d.job_id, { to_email: emailVal });
                        await api.saveToGmailDraft(d.job_id);
                        notify('Draft saved in Gmail!', 'success');
                        onRefresh();
                      } catch (err) {
                        notify(err.message, 'error');
                      }
                    }}
                    className="h-9 px-3 rounded-xl bg-[#6C5CE7] disabled:opacity-40 text-xs font-semibold text-white cursor-pointer"
                  >
                    Save Gmail Draft
                  </button>
                  <button
                    disabled={!emailVal}
                    onClick={async () => {
                      try {
                        await api.updateGmailDraft(d.job_id, { to_email: emailVal });
                        await api.approveAndSendGmail(d.job_id);
                        notify('Approved & Sent via Gmail!', 'success');
                        onRefresh();
                      } catch (err) {
                        notify(err.message, 'error');
                      }
                    }}
                    className="h-9 px-3 rounded-xl bg-[#22B573] disabled:opacity-40 text-xs font-semibold text-white inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Send className="w-3.5 h-3.5" /> Approve & Send
                  </button>
                </div>

                <pre className="p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] text-xs text-[var(--text-secondary)] whitespace-pre-wrap font-sans">
                  {d.body}
                </pre>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function ExcelManagementView({ excelInfo, onSync, busy }) {
  const [selectedSheet, setSelectedSheet] = useState('Dashboard');
  const [previewRows, setPreviewRows] = useState([]);
  const [loadingPreview, setLoadingPreview] = useState(false);

  useEffect(() => {
    let active = true;
    setLoadingPreview(true);
    api
      .getExcelPreview(selectedSheet, 25)
      .then((res) => {
        if (active) setPreviewRows(res.rows || []);
      })
      .catch(() => {
        if (active) setPreviewRows([]);
      })
      .finally(() => {
        if (active) setLoadingPreview(false);
      });
    return () => {
      active = false;
    };
  }, [selectedSheet, excelInfo?.last_synced_at]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-[var(--text-main)]">Excel Management</h2>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Live 10-worksheet workbook synchronization &amp; spreadsheet preview
          </p>
        </div>
        <div className="flex gap-2">
          <button
            disabled={busy}
            onClick={onSync}
            className="h-9 px-4 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} /> Sync Now
          </button>
          <button
            type="button"
            onClick={() => api.downloadExcel(excelInfo?.filename || 'Ramesh_AI_Job_Tracker.xlsx').catch((e) => alert(e.message))}
            className="h-9 px-4 rounded-xl bg-[#22B573] hover:opacity-90 text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" /> Export Excel
          </button>
        </div>
      </div>

      {/* Workbook Metadata Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="jobick-card p-4">
          <div className="text-[11px] text-[var(--text-secondary)]">Workbook Name</div>
          <div className="text-xs font-bold text-[var(--text-main)] mt-1 truncate">
            {excelInfo?.filename || 'Ramesh_AI_Job_Tracker.xlsx'}
          </div>
        </div>
        <div className="jobick-card p-4">
          <div className="text-[11px] text-[var(--text-secondary)]">Connection Status</div>
          <div className="mt-1.5">
            <StatusBadge status={excelInfo?.exists ? 'Connected & Synced' : 'Not Created'} />
          </div>
        </div>
        <div className="jobick-card p-4">
          <div className="text-[11px] text-[var(--text-secondary)]">Last Synchronisation</div>
          <div className="text-xs font-semibold text-[var(--text-main)] mt-1">
            {excelInfo?.last_synced_at ? new Date(excelInfo.last_synced_at).toLocaleString() : 'Not synced'}
          </div>
        </div>
        <div className="jobick-card p-4">
          <div className="text-[11px] text-[var(--text-secondary)]">Tracked Jobs / Duplicates Blocked</div>
          <div className="text-xl font-extrabold text-[#6C5CE7] mt-0.5">
            {excelInfo?.total_records ?? 0}{' '}
            <span className="text-xs font-semibold text-[var(--text-secondary)]">
              / {excelInfo?.duplicates_blocked ?? 0} dup
            </span>
          </div>
        </div>
      </div>

      {/* Worksheet Tabs + Spreadsheet Preview */}
      <div className="jobick-card p-5 space-y-4">
        <div className="flex items-center gap-2 flex-wrap">
          <FileSpreadsheet className="w-4 h-4 text-[#22B573]" />
          <span className="text-xs font-bold text-[var(--text-main)] mr-2">
            {(excelInfo?.worksheets || []).length || 10} Synchronized Worksheets:
          </span>
          {(excelInfo?.worksheets || []).map((ws) => (
            <button
              key={ws}
              onClick={() => setSelectedSheet(ws)}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-colors cursor-pointer ${
                selectedSheet === ws
                  ? 'bg-[#6C5CE7] text-white'
                  : 'bg-[var(--bg-muted)] text-[var(--text-secondary)] hover:text-[var(--text-main)] border border-[var(--border-color)]'
              }`}
            >
              {ws}
            </button>
          ))}
        </div>

        <div className="border border-[var(--border-color)] rounded-xl overflow-x-auto bg-[var(--bg-muted)]">
          {loadingPreview ? (
            <div className="p-6 text-center text-xs text-[var(--text-secondary)]">Loading worksheet preview...</div>
          ) : previewRows.length === 0 ? (
            <div className="p-6 text-center text-xs text-[var(--text-secondary)]">Worksheet is empty.</div>
          ) : (
            <table className="w-full text-left text-[11px] border-collapse font-mono">
              <tbody>
                {previewRows.map((row, rIdx) => (
                  <tr
                    key={rIdx}
                    className={
                      rIdx === 0
                        ? 'bg-[#6C5CE7]/10 font-bold text-[var(--text-main)]'
                        : 'border-t border-[var(--border-color)] text-[var(--text-secondary)]'
                    }
                  >
                    <td className="px-2.5 py-2 border-r border-[var(--border-color)] text-[10px] opacity-60 w-8">
                      {rIdx + 1}
                    </td>
                    {row.map((cell, cIdx) => (
                      <td
                        key={cIdx}
                        className="px-3 py-2 border-r border-[var(--border-color)] max-w-xs truncate"
                      >
                        {cell}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}

export function LogsView({ logs, firecrawlStatus }) {
  const fcLogs = firecrawlStatus?.recent_requests || [];
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-extrabold text-[var(--text-main)]">Monitoring Logs &amp; Firecrawl API Credits</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
          Audit trail of standby checks, discovery cycles, and Firecrawl v2 request/credit usage
        </p>
      </div>

      {firecrawlStatus && (
        <div className="jobick-card p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-[var(--text-main)]">
              Firecrawl API Request Logs (Total Credits Used: {firecrawlStatus.total_credits_used ?? 0})
            </h3>
            <span className="text-xs text-[var(--text-secondary)]">
              Success: {firecrawlStatus.successful_requests ?? 0} • Failed: {firecrawlStatus.failed_requests ?? 0}
            </span>
          </div>
          {fcLogs.length === 0 ? (
            <p className="text-xs text-[var(--text-secondary)]">No Firecrawl API requests executed yet (STANDBY MODE).</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--border-color)] text-[11px] uppercase text-[var(--text-secondary)]">
                    <th className="p-2.5">Time</th>
                    <th className="p-2.5">Endpoint</th>
                    <th className="p-2.5">Target / Query</th>
                    <th className="p-2.5">Status</th>
                    <th className="p-2.5">Credits</th>
                    <th className="p-2.5">Discovered / Extracted</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-color)]">
                  {fcLogs.map((r) => (
                    <tr key={r.id}>
                      <td className="p-2.5 font-mono text-[11px] text-[var(--text-secondary)]">{r.created_at?.slice(0, 19).replace('T', ' ')}</td>
                      <td className="p-2.5 font-mono text-[var(--text-main)]">{r.endpoint}</td>
                      <td className="p-2.5 text-[var(--text-secondary)] max-w-xs truncate">{r.target_url || r.query}</td>
                      <td className="p-2.5"><StatusBadge status={r.status} /></td>
                      <td className="p-2.5 font-bold text-[#6C5CE7]">{r.credits_used}</td>
                      <td className="p-2.5 font-mono">{r.jobs_discovered} / {r.jobs_extracted}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {logs.length === 0 ? (
        <EmptyState
          icon={Terminal}
          title="No Monitoring Logs Yet"
          description="Logs appear when you prepare the system or activate monitoring."
        />
      ) : (
        <div className="jobick-card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border-color)] text-[11px] uppercase text-[var(--text-secondary)]">
                <th className="p-3.5">Timestamp</th>
                <th className="p-3.5">Source</th>
                <th className="p-3.5">Trigger</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5">Found / New / Dup / LocRej</th>
                <th className="p-3.5">Message</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-color)]">
              {logs.map((l) => (
                <tr key={l.id} className="hover:bg-[var(--bg-hover)]">
                  <td className="p-3.5 font-mono text-[11px] text-[var(--text-secondary)]">
                    {l.created_at?.slice(0, 19).replace('T', ' ')}
                  </td>
                  <td className="p-3.5 font-bold text-[var(--text-main)]">{l.source}</td>
                  <td className="p-3.5 text-[var(--text-secondary)]">{l.trigger_type}</td>
                  <td className="p-3.5"><StatusBadge status={l.status} /></td>
                  <td className="p-3.5 font-mono text-[var(--text-main)]">
                    {l.jobs_found} / {l.new_jobs} / {l.duplicates_skipped} / {l.rejected_location}
                  </td>
                  <td className="p-3.5 text-[var(--text-secondary)] max-w-md">{l.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function SettingsView({ profiles, settingsData, gmailStatus, connections = [], publicDiscoveryOnly = true, onRefresh, notify }) {
  const [aiMatchingEnabled, setAiMatchingEnabled] = useState(settingsData?.ai_matching_enabled ?? true);
  const [geminiKey, setGeminiKey] = useState('');
  const [firecrawlKey, setFirecrawlKey] = useState('');
  const [firecrawlWatchUrls, setFirecrawlWatchUrls] = useState(
    (settingsData?.firecrawl_watch_urls || []).join('\n')
  );
  const [boardsJson, setBoardsJson] = useState(settingsData?.company_career_boards || '[]');
  const [naukriFeeds, setNaukriFeeds] = useState(settingsData?.naukri_alert_feed_urls || '');
  const [founditFeeds, setFounditFeeds] = useState(settingsData?.foundit_alert_feed_urls || '');
  const [indeedFeeds, setIndeedFeeds] = useState(settingsData?.indeed_rss_feeds || '');
  const [instahyreFeeds, setInstahyreFeeds] = useState(settingsData?.instahyre_alert_feed_urls || '');
  const [cutshortFeeds, setCutshortFeeds] = useState(settingsData?.cutshort_alert_feed_urls || '');
  const [wellfoundFeeds, setWellfoundFeeds] = useState(settingsData?.wellfound_alert_feed_urls || '');
  const [hiristFeeds, setHiristFeeds] = useState(settingsData?.hirist_alert_feed_urls || '');
  const [glassdoorFeeds, setGlassdoorFeeds] = useState(settingsData?.glassdoor_alert_feed_urls || '');
  const [interval, setIntervalVal] = useState(settingsData?.scheduler_interval_minutes || 45);
  const [naukriLabel, setNaukriLabel] = useState('Ramesh Naukri Authorised Alerts');
  const [naukriToken, setNaukriToken] = useState('');

  const liConn = connections.find((c) => c.portal_code === 'linkedin');
  const nkConn = connections.find((c) => c.portal_code === 'naukri');

  const saveSettings = async (e) => {
    e.preventDefault();
    try {
      await api.updateSettings({
        ai_matching_enabled: aiMatchingEnabled,
        gemini_api_key: geminiKey || null,
        firecrawl_api_key: firecrawlKey || null,
        firecrawl_watch_urls: firecrawlWatchUrls
          .split(/\r?\n/)
          .map((u) => u.trim())
          .filter(Boolean),
        company_career_boards: boardsJson,
        naukri_alert_feed_urls: naukriFeeds,
        foundit_alert_feed_urls: founditFeeds,
        indeed_rss_feeds: indeedFeeds,
        instahyre_alert_feed_urls: instahyreFeeds,
        cutshort_alert_feed_urls: cutshortFeeds,
        wellfound_alert_feed_urls: wellfoundFeeds,
        hirist_alert_feed_urls: hiristFeeds,
        glassdoor_alert_feed_urls: glassdoorFeeds,
        scheduler_interval_minutes: Number(interval),
      });
      setGeminiKey('');
      setFirecrawlKey('');
      notify('Configuration saved & synced to Excel.', 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    }
  };

  const connectGmail = async () => {
    try {
      const res = await api.startGmailOAuth();
      window.open(res.auth_url, '_blank');
    } catch (err) {
      notify(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-extrabold text-[var(--text-main)]">Settings, Resume Profiles & Credentials</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
          Upload your two PDF resumes, configure Gemini API, and connect Gmail OAuth before activation
        </p>
      </div>

      {/* Dual Candidate Profiles (Redesigned) */}
      <CandidateProfilesSection profiles={profiles} onRefresh={onRefresh} notify={notify} />

      {/* Connected Accounts / Scope Notice */}
      {publicDiscoveryOnly ? (
        <div className="jobick-card p-5 space-y-2 border border-[#6C5CE7]/30">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <h3 className="text-sm font-bold text-[var(--text-main)]">
              Personal Account Connections &amp; Outbound Automation Disabled
            </h3>
            <StatusBadge status="Public Discovery + Excel Only" />
          </div>
          <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
            In this phase, personal <strong>LinkedIn OAuth</strong>, <strong>Naukri account login</strong>,{' '}
            <strong>Gmail OAuth/sending</strong>, LinkedIn DMs, and auto-applications are disabled and{' '}
            <strong>not required</strong>. Public job listings are discovered via Firecrawl &amp; official public ATS
            feeds, analysed with Gemini AI (independently of Firecrawl), and exported to{' '}
            <code className="font-mono">Ramesh_AI_Job_Tracker.xlsx</code>.
          </p>
        </div>
      ) : (
        <>
          <ConnectedAccountsSection connections={connections} onRefresh={onRefresh} notify={notify} />

          {/* Gmail OAuth */}
          <div className="jobick-card p-5 flex items-center justify-between flex-wrap gap-3">
            <div className="space-y-1">
              <h3 className="text-sm font-bold text-[var(--text-main)] flex items-center gap-2">
                <Mail className="w-4 h-4 text-[#E85D75]" /> Gmail OAuth 2.0 Integration (Independent Gate)
              </h3>
              <p className="text-xs text-[var(--text-secondary)]">
                {gmailStatus?.connected
                  ? `Connected as ${gmailStatus.account_email}`
                  : gmailStatus?.setup_instructions || 'Ready to connect Gmail'}
              </p>
              <p className="text-[11px] text-[var(--text-secondary)]">
                Local URI: <code className="font-mono">{gmailStatus?.local_redirect_uri || 'http://localhost:8000/api/gmail/oauth/callback'}</code> • Production HTTPS URI: <code className="font-mono">{gmailStatus?.production_redirect_uri || 'Set PUBLIC_BASE_URL=https://...'}</code>
              </p>
            </div>
            <button
              onClick={connectGmail}
              className="h-9 px-4 rounded-xl bg-[#E85D75] hover:opacity-90 text-xs font-semibold text-white cursor-pointer"
            >
              {gmailStatus?.connected ? 'Reconnect Gmail OAuth' : 'Connect Gmail OAuth'}
            </button>
          </div>
        </>
      )}

      {/* API Keys & Feeds */}
      <form onSubmit={saveSettings} className="jobick-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-[var(--text-main)]">AI Matching & Job Feed Configuration</h3>
          <label className="inline-flex items-center gap-2 text-xs font-semibold text-[var(--text-main)] cursor-pointer">
            <input
              type="checkbox"
              checked={aiMatchingEnabled}
              onChange={(e) => setAiMatchingEnabled(e.target.checked)}
              className="rounded accent-[#6C5CE7]"
            />
            Enable Gemini AI Matching (requires Gemini API key)
          </label>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">
              Gemini API Key ({settingsData?.gemini_configured ? 'Configured' : 'Not Configured — using rubric fallback'})
            </label>
            <input
              type="password"
              placeholder="Paste AIza... Gemini API key"
              value={geminiKey}
              onChange={(e) => setGeminiKey(e.target.value)}
              className="jobick-input w-full h-10 px-3 text-xs"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">
              Firecrawl API Key ({settingsData?.firecrawl_configured ? 'Configured (Server-side)' : 'Not Configured'})
            </label>
            <input
              type="password"
              placeholder="Paste fc-... Firecrawl v2 API key"
              value={firecrawlKey}
              onChange={(e) => setFirecrawlKey(e.target.value)}
              className="jobick-input w-full h-10 px-3 text-xs"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">
              Polling Interval (15–120 minutes, default 30)
            </label>
            <input
              type="number"
              min={15}
              max={120}
              value={interval}
              onChange={(e) => setIntervalVal(e.target.value)}
              className="jobick-input w-full h-10 px-3 text-xs"
            />
          </div>
        </div>
        <div>
          <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">
            Firecrawl Watched Public Career URLs (one URL per line — checked via /v2/scrape changeTracking)
          </label>
          <textarea
            rows={3}
            value={firecrawlWatchUrls}
            onChange={(e) => setFirecrawlWatchUrls(e.target.value)}
            className="jobick-input w-full p-3 text-xs font-mono"
          />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">Naukri Alert Feed URLs (CSV)</label>
            <input value={naukriFeeds} onChange={(e) => setNaukriFeeds(e.target.value)} className="jobick-input w-full h-10 px-3 text-xs" />
          </div>
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">Foundit Alert Feed URLs (CSV)</label>
            <input value={founditFeeds} onChange={(e) => setFounditFeeds(e.target.value)} className="jobick-input w-full h-10 px-3 text-xs" />
          </div>
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">Indeed RSS Feed URLs (CSV)</label>
            <input value={indeedFeeds} onChange={(e) => setIndeedFeeds(e.target.value)} className="jobick-input w-full h-10 px-3 text-xs" />
          </div>
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">Instahyre Feed URLs (CSV)</label>
            <input value={instahyreFeeds} onChange={(e) => setInstahyreFeeds(e.target.value)} className="jobick-input w-full h-10 px-3 text-xs" />
          </div>
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">Cutshort Feed URLs (CSV)</label>
            <input value={cutshortFeeds} onChange={(e) => setCutshortFeeds(e.target.value)} className="jobick-input w-full h-10 px-3 text-xs" />
          </div>
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">Wellfound Feed URLs (CSV)</label>
            <input value={wellfoundFeeds} onChange={(e) => setWellfoundFeeds(e.target.value)} className="jobick-input w-full h-10 px-3 text-xs" />
          </div>
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">Hirist Feed URLs (CSV)</label>
            <input value={hiristFeeds} onChange={(e) => setHiristFeeds(e.target.value)} className="jobick-input w-full h-10 px-3 text-xs" />
          </div>
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">Glassdoor Feed URLs (CSV)</label>
            <input value={glassdoorFeeds} onChange={(e) => setGlassdoorFeeds(e.target.value)} className="jobick-input w-full h-10 px-3 text-xs" />
          </div>
        </div>
        <div>
          <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">
            Company Career Official ATS Boards (Greenhouse / Lever / Ashby JSON)
          </label>
          <textarea
            rows={7}
            value={boardsJson}
            onChange={(e) => setBoardsJson(e.target.value)}
            className="jobick-input w-full p-3 text-xs font-mono"
          />
        </div>
        <button type="submit" className="h-10 px-5 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] text-xs font-semibold text-white cursor-pointer">
          Save Settings
        </button>
      </form>
    </div>
  );
}
