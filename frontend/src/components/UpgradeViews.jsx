import React, { useState } from 'react';
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Copy,
  Edit3,
  ExternalLink,
  Globe,
  Linkedin,
  PlayCircle,
  Plus,
  Send,
  UserCheck,
} from 'lucide-react';
import { api } from '../api';
import { JobsDirectoryView } from './OverviewAndJobsViews';
import { EmptyState, MatchScoreIndicator, ModalDialog, StatusBadge } from './ui';

const ELEVEN_SOURCES = [
  'LinkedIn',
  'Naukri',
  'Foundit',
  'Indeed',
  'Instahyre',
  'Cutshort',
  'Wellfound',
  'Hirist',
  'Glassdoor',
  'Company Careers',
  'Firecrawl',
];

export function MultiPortalSearchView({
  jobs,
  savedJobIds,
  masterControl,
  monitoring,
  firecrawlStatus,
  externalSearch,
  onToggleSave,
  onOpenJob,
  onOpenImport,
  onRunSource,
  onPrepare,
  onDecide,
  onRefresh,
  notify,
  busy,
}) {
  const [selectedSource, setSelectedSource] = useState('All');
  const sourceStats = monitoring?.source_connection_status || {};
  const isStandby = !masterControl || masterControl.system_mode !== 'active';

  return (
    <div className="space-y-5">
      <div className="jobick-card p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-extrabold text-[var(--text-main)] flex items-center gap-2">
              <Globe className="w-5 h-5 text-[#6C5CE7]" /> Multi-Portal Job Search (11 Sources incl. Firecrawl)
            </h2>
            <p className="text-xs text-[var(--text-secondary)] mt-0.5">
              Select any portal to filter opportunities, inspect integration method, or import an authorised alert/URL
            </p>
          </div>
          <StatusBadge status={masterControl?.status_banner || 'STANDBY – AUTOMATION NOT STARTED'} />
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
          {ELEVEN_SOURCES.map((src) => {
            const count = jobs.filter((j) => j.source === src).length;
            const active = selectedSource === src;
            const conn = sourceStats[src];
            return (
              <button
                key={src}
                onClick={() => setSelectedSource(active ? 'All' : src)}
                className={`p-3 rounded-xl border text-left transition-colors cursor-pointer ${
                  active
                    ? 'border-[#6C5CE7] bg-[#6C5CE7]/10'
                    : 'border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-[var(--text-main)] truncate">{src}</span>
                  <span className="text-xs font-extrabold text-[#6C5CE7]">{count}</span>
                </div>
                <div className="mt-1.5">
                  <StatusBadge status={conn?.status || 'standby'} />
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {firecrawlStatus && (selectedSource === 'All' || selectedSource === 'Firecrawl') && (
        <div className="jobick-card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-[var(--text-main)]">
                Firecrawl Web Data API v2 (/v2/search, /v2/map, /v2/scrape, changeTracking)
              </h3>
              <p className="text-xs text-[var(--text-secondary)]">
                Public ATS &amp; career page discovery — never bypasses auth/CAPTCHA/OTP • Key:{' '}
                <strong>{firecrawlStatus.api_key_configured ? 'Configured (Server-side)' : 'Not Configured'}</strong>
              </p>
            </div>
            <button
              disabled={busy || isStandby || !firecrawlStatus.api_key_configured}
              title={isStandby ? 'Disabled in STANDBY MODE' : 'Check watched career URLs via Firecrawl changeTracking'}
              onClick={async () => {
                try {
                  const res = await api.runFirecrawlMonitor();
                  notify(`Checked watched URLs (${res.credits_used} credits used).`, 'success');
                  onRefresh();
                } catch (err) {
                  notify(err.message, 'error');
                }
              }}
              className="h-9 px-3.5 rounded-xl bg-[#6C5CE7] disabled:opacity-40 text-xs font-semibold text-white cursor-pointer"
            >
              {isStandby ? 'Change Check (Standby)' : 'Check Watched URLs'}
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Extracted Firecrawl Jobs</div>
              <div className="text-lg font-extrabold text-[var(--text-main)]">{firecrawlStatus.discovered_jobs_count ?? 0}</div>
            </div>
            <div className="p-3 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Successful Requests</div>
              <div className="text-lg font-extrabold text-[#22B573]">{firecrawlStatus.successful_requests ?? 0}</div>
            </div>
            <div className="p-3 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Failed Requests</div>
              <div className="text-lg font-extrabold text-[#E85D75]">{firecrawlStatus.failed_requests ?? 0}</div>
            </div>
            <div className="p-3 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">API Credits Used</div>
              <div className="text-lg font-extrabold text-[#6C5CE7]">{firecrawlStatus.total_credits_used ?? 0}</div>
            </div>
            <div className="p-3 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Duplicates Skipped</div>
              <div className="text-lg font-extrabold text-[var(--text-main)]">{firecrawlStatus.duplicates_skipped ?? 0}</div>
            </div>
          </div>

          <div className="text-xs text-[var(--text-secondary)]">
            <strong>Watched Public Career URLs ({(firecrawlStatus.watch_urls || []).length}):</strong>{' '}
            {(firecrawlStatus.watch_urls || []).join(' • ')}
          </div>
        </div>
      )}

      <JobsDirectoryView
        title={selectedSource === 'All' ? 'All 11 Portals — Unified Results' : `${selectedSource} Jobs`}
        subtitle={sourceStats[selectedSource]?.message}
        sourceFilter={selectedSource}
        jobs={jobs}
        savedJobIds={savedJobIds}
        masterControl={masterControl}
        externalSearch={externalSearch}
        onToggleSave={onToggleSave}
        onOpenJob={onOpenJob}
        onOpenImport={onOpenImport}
        onRunSource={onRunSource}
        onPrepare={onPrepare}
        onDecide={onDecide}
        busy={busy}
      />
    </div>
  );
}

export function LinkedInPostsView({ posts, connections = [], onRefresh, notify }) {
  const [showAdd, setShowAdd] = useState(false);
  const liConn = connections.find((c) => c.portal_code === 'linkedin');
  const postPerm = liConn?.permission_details?.public_job_post_discovery || 'Restricted';
  const [form, setForm] = useState({
    post_url: '',
    title: '',
    company: '',
    location: 'Bangalore, Karnataka',
    description: '',
    poster_name: '',
    poster_profile_url: '',
    poster_designation: '',
    poster_contact_info: '',
    post_date: '',
  });
  const [busy, setBusy] = useState(false);

  const submitPost = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.importLinkedInPost(form);
      setShowAdd(false);
      setForm({
        post_url: '',
        title: '',
        company: '',
        location: 'Bangalore, Karnataka',
        description: '',
        poster_name: '',
        poster_profile_url: '',
        poster_designation: '',
        poster_contact_info: '',
        post_date: '',
      });
      notify('LinkedIn Job Post imported, poster classified, and AI matched.', 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-[var(--text-main)]">LinkedIn Job Posts (Individual & Recruiter Posts)</h2>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5 flex items-center gap-2 flex-wrap">
            <span>Distinguishes ordinary LinkedIn hiring posts from LinkedIn Jobs listings</span>
            <span>• Account:</span>
            <StatusBadge status={liConn?.connection_status || 'Not Connected'} />
            <span>• Post Discovery:</span>
            <StatusBadge status={postPerm} />
          </p>
        </div>
        <button
          onClick={() => setShowAdd(true)}
          className="h-9 px-4 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5" /> Import LinkedIn Post
        </button>
      </div>

      {posts.length === 0 ? (
        <EmptyState
          icon={Linkedin}
          title="No LinkedIn Job Posts Imported Yet"
          description="Import a public/shared LinkedIn hiring post URL with poster details to classify the author role, score against your resumes, and draft a personalized DM."
          action={
            <button
              onClick={() => setShowAdd(true)}
              className="h-9 px-4 rounded-xl bg-[#6C5CE7] text-xs font-semibold text-white cursor-pointer"
            >
              Import LinkedIn Job Post
            </button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {posts.map((p) => (
            <div key={p.post_id} className="jobick-card p-5 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-[11px] font-bold text-[#6C5CE7]">{p.post_id}</span>
                    <StatusBadge status={p.poster_role_type} />
                    <StatusBadge status={p.normalized_city} />
                  </div>
                  <h3 className="text-base font-bold text-[var(--text-main)] mt-1">{p.title}</h3>
                  <p className="text-xs text-[var(--text-secondary)]">
                    {p.company} • Post Date: {p.post_date || 'Not listed'}
                  </p>
                </div>
                {p.match_score !== null && (
                  <div className="text-right">
                    <div className="text-lg font-extrabold text-[#22B573]">{p.match_score}%</div>
                    <div className="text-[10px] text-[var(--text-secondary)]">AI Score</div>
                  </div>
                )}
              </div>

              <div className="p-3 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] text-xs space-y-1">
                <div>
                  <strong>Poster:</strong> {p.poster_name || 'Not disclosed'}{' '}
                  {p.poster_designation ? `(${p.poster_designation})` : ''}
                </div>
                <div>
                  <strong>Public Profile ID:</strong> {p.poster_profile_id || 'Unavailable'}
                </div>
                <div>
                  <strong>Public Contact:</strong> {p.poster_contact_info || 'Not disclosed'}
                </div>
              </div>

              <p className="text-xs text-[var(--text-secondary)] line-clamp-3">{p.description}</p>

              <div className="pt-2 border-t border-[var(--border-color)] flex flex-wrap gap-2">
                <a
                  href={p.post_url}
                  target="_blank"
                  rel="noreferrer"
                  className="h-8 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1"
                >
                  View Post <ExternalLink className="w-3 h-3" />
                </a>
                {p.poster_profile_url && (
                  <a
                    href={p.poster_profile_url}
                    target="_blank"
                    rel="noreferrer"
                    className="h-8 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[#4C8BF5] inline-flex items-center gap-1"
                  >
                    Poster Profile <ExternalLink className="w-3 h-3" />
                  </a>
                )}
                <button
                  onClick={async () => {
                    await api.prepareApplication(p.job_id);
                    notify('DM draft & application package prepared!', 'success');
                    onRefresh();
                  }}
                  className="h-8 px-3 rounded-xl bg-[#6C5CE7] text-xs font-semibold text-white ml-auto cursor-pointer"
                >
                  Prepare DM & Application
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <ModalDialog open={showAdd} title="Import LinkedIn Job Post & Poster Details" onClose={() => setShowAdd(false)}>
        <form onSubmit={submitPost} className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input required placeholder="Job Title (e.g. UI/UX Designer)" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="jobick-input h-10 px-3 text-xs" />
            <input required placeholder="Company Name" value={form.company} onChange={(e) => setForm({ ...form, company: e.target.value })} className="jobick-input h-10 px-3 text-xs" />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input required placeholder="Location (Bangalore or Chennai ONLY)" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} className="jobick-input h-10 px-3 text-xs" />
            <input required placeholder="LinkedIn Post URL (https://www.linkedin.com/posts/...)" value={form.post_url} onChange={(e) => setForm({ ...form, post_url: e.target.value })} className="jobick-input h-10 px-3 text-xs" />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input placeholder="Poster Full Name (only if visible)" value={form.poster_name} onChange={(e) => setForm({ ...form, poster_name: e.target.value })} className="jobick-input h-10 px-3 text-xs" />
            <input placeholder="Poster Public Profile URL (https://linkedin.com/in/...)" value={form.poster_profile_url} onChange={(e) => setForm({ ...form, poster_profile_url: e.target.value })} className="jobick-input h-10 px-3 text-xs" />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <input placeholder="Poster Designation" value={form.poster_designation} onChange={(e) => setForm({ ...form, poster_designation: e.target.value })} className="jobick-input h-10 px-3 text-xs" />
            <input placeholder="Public Email / Contact (if posted)" value={form.poster_contact_info} onChange={(e) => setForm({ ...form, poster_contact_info: e.target.value })} className="jobick-input h-10 px-3 text-xs" />
            <input placeholder="Post Date (e.g. 2026-12-10)" value={form.post_date} onChange={(e) => setForm({ ...form, post_date: e.target.value })} className="jobick-input h-10 px-3 text-xs" />
          </div>
          <textarea required rows={4} placeholder="Paste full LinkedIn post text..." value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="jobick-input w-full p-3 text-xs" />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowAdd(false)} className="h-9 px-4 rounded-xl border border-[var(--border-color)] text-xs font-semibold cursor-pointer">Cancel</button>
            <button disabled={busy} type="submit" className="h-9 px-4 rounded-xl bg-[#6C5CE7] text-xs font-semibold text-white cursor-pointer">
              {busy ? 'Importing...' : 'Save & Analyse Post'}
            </button>
          </div>
        </form>
      </ModalDialog>
    </div>
  );
}

export function LinkedInPostersView({ posts }) {
  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-extrabold text-[var(--text-main)]">LinkedIn Job Posters</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
          Individual authors, recruiters, hiring managers, and company pages identified from LinkedIn posts
        </p>
      </div>

      {posts.length === 0 ? (
        <EmptyState
          icon={UserCheck}
          title="No Individual Job Posters Identified Yet"
          description="Import LinkedIn hiring posts on the LinkedIn Job Posts page to extract poster identity, public profile URL, and role type."
        />
      ) : (
        <div className="jobick-card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border-color)] text-[11px] uppercase text-[var(--text-secondary)]">
                <th className="p-3.5">Poster Name</th>
                <th className="p-3.5">Role Type</th>
                <th className="p-3.5">Designation</th>
                <th className="p-3.5">Company</th>
                <th className="p-3.5">Public Profile ID</th>
                <th className="p-3.5">Public Contact</th>
                <th className="p-3.5">Linked Role</th>
                <th className="p-3.5">DM Status</th>
                <th className="p-3.5 text-right">Links</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-color)]">
              {posts.map((p) => (
                <tr key={p.post_id} className="hover:bg-[var(--bg-hover)]">
                  <td className="p-3.5 font-bold text-[var(--text-main)]">{p.poster_name || 'Unknown Author'}</td>
                  <td className="p-3.5"><StatusBadge status={p.poster_role_type} /></td>
                  <td className="p-3.5 text-[var(--text-secondary)]">{p.poster_designation || 'Not stated'}</td>
                  <td className="p-3.5 text-[var(--text-main)]">{p.company}</td>
                  <td className="p-3.5 font-mono text-[11px] text-[var(--text-secondary)]">{p.poster_profile_id || '—'}</td>
                  <td className="p-3.5 text-[var(--text-secondary)]">{p.poster_contact_info || 'None'}</td>
                  <td className="p-3.5 text-[var(--text-main)]">{p.title}</td>
                  <td className="p-3.5"><StatusBadge status={p.dm_status} /></td>
                  <td className="p-3.5 text-right space-x-2">
                    {p.poster_profile_url && (
                      <a href={p.poster_profile_url} target="_blank" rel="noreferrer" className="text-[#4C8BF5] font-semibold hover:underline">
                        Profile
                      </a>
                    )}
                    <a href={p.post_url} target="_blank" rel="noreferrer" className="text-[#6C5CE7] font-semibold hover:underline">
                      Post
                    </a>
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

export function LinkedInDMManagementView({ dms, connections, onRefresh, notify }) {
  const [editingJobId, setEditingJobId] = useState(null);
  const [draftText, setDraftText] = useState('');

  const liConn = (connections || []).find((c) => c.portal_code === 'linkedin');
  const dmPermitted = Boolean(liConn?.dm_sending_permitted);

  const copyMessage = async (dm) => {
    await navigator.clipboard.writeText(dm.message_body);
    await api.updateLinkedInDM(dm.job_id, { status: 'Copied' });
    notify('Message copied! Open recruiter profile to send manually.', 'success');
    onRefresh();
  };

  const approveDM = async (jobId) => {
    await api.approveLinkedInDM(jobId);
    notify('LinkedIn DM individually approved.', 'success');
    onRefresh();
  };

  const sendDM = async (jobId) => {
    try {
      await api.sendLinkedInDM(jobId);
      notify('Sent via authorised LinkedIn messaging.', 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-[var(--text-main)]">LinkedIn DM Management</h2>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Requires separate DM approval. Authorised OAuth messaging: {dmPermitted ? 'Permitted' : 'Not granted — copy-ready manual handoff active'}
          </p>
        </div>
      </div>

      {dms.length === 0 ? (
        <EmptyState
          icon={Linkedin}
          title="No LinkedIn DM Drafts Prepared"
          description="Prepare an application on any job or LinkedIn post to generate a personalized recruiter DM with your portfolio link."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {dms.map((dm) => {
            const isEditing = editingJobId === dm.job_id;
            return (
              <div key={dm.job_id} className="jobick-card p-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-sm font-bold text-[var(--text-main)]">{dm.recruiter_name}</div>
                    <div className="text-xs text-[var(--text-secondary)]">
                      {dm.company} • {dm.job_title} • Resume: <strong className="text-[#6C5CE7]">{dm.recommended_profile}</strong>
                    </div>
                  </div>
                  <div className="flex gap-1.5">
                    <StatusBadge status={`Approval: ${dm.approval_status}`} />
                    <StatusBadge status={dm.status} />
                  </div>
                </div>

                {isEditing ? (
                  <div className="space-y-2">
                    <textarea
                      rows={6}
                      value={draftText}
                      onChange={(e) => setDraftText(e.target.value)}
                      className="jobick-input w-full p-3 text-xs"
                    />
                    <div className="flex gap-2">
                      <button
                        onClick={async () => {
                          await api.updateLinkedInDM(dm.job_id, { message_body: draftText });
                          setEditingJobId(null);
                          notify('DM message updated.', 'success');
                          onRefresh();
                        }}
                        className="h-8 px-3 rounded-lg bg-[#6C5CE7] text-xs font-semibold text-white cursor-pointer"
                      >
                        Save Edits
                      </button>
                      <button onClick={() => setEditingJobId(null)} className="h-8 px-3 rounded-lg border border-[var(--border-color)] text-xs cursor-pointer">
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <pre className="p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] text-xs text-[var(--text-main)] whitespace-pre-wrap font-sans">
                    {dm.message_body}
                  </pre>
                )}

                <div className="flex flex-wrap gap-2 pt-1">
                  {dm.linkedin_url && (
                    <a
                      href={dm.linkedin_url}
                      target="_blank"
                      rel="noreferrer"
                      className="h-8 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[#4C8BF5] inline-flex items-center gap-1"
                    >
                      View Recruiter Profile <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                  {dm.post_url && (
                    <a
                      href={dm.post_url}
                      target="_blank"
                      rel="noreferrer"
                      className="h-8 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1"
                    >
                      View Job Post <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                  <button
                    onClick={() => {
                      setEditingJobId(dm.job_id);
                      setDraftText(dm.message_body);
                    }}
                    className="h-8 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Edit3 className="w-3 h-3" /> Edit Message
                  </button>
                  <button
                    onClick={() => copyMessage(dm)}
                    className="h-8 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Copy className="w-3 h-3" /> Copy Message
                  </button>
                  <button
                    disabled={dm.approval_status === 'approved'}
                    onClick={() => approveDM(dm.job_id)}
                    className="h-8 px-3 rounded-xl bg-[#22B573] disabled:opacity-45 text-xs font-semibold text-white inline-flex items-center gap-1 cursor-pointer"
                  >
                    <CheckCircle2 className="w-3 h-3" /> Approve Message
                  </button>
                  <button
                    disabled={!dmPermitted || dm.approval_status !== 'approved'}
                    title={!dmPermitted ? 'Authorised LinkedIn messaging scope not granted — use Copy + Profile' : 'Send via authorised LinkedIn integration'}
                    onClick={() => sendDM(dm.job_id)}
                    className="h-8 px-3 rounded-xl bg-[#6C5CE7] disabled:opacity-40 text-xs font-semibold text-white inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Send className="w-3 h-3" /> Send Message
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

export function PortalApplicationsView({
  title,
  subtitle,
  portalType,
  jobs,
  connections,
  masterControl,
  onOpenJob,
  onDecide,
  onRefresh,
  notify,
}) {
  const [confirmRefs, setConfirmRefs] = useState({});
  const isStandby = !masterControl || masterControl.system_mode !== 'active';

  const portalCode = portalType === 'naukri' ? 'naukri' : 'company_careers';
  const conn = (connections || []).find((c) => c.portal_code === portalCode);
  const relevantJobs = jobs.filter((j) => {
    if (portalType === 'naukri') return j.source === 'Naukri' || j.application?.portal_type === 'naukri';
    return j.source === 'Company Careers' || j.application?.portal_type === 'company_careers';
  });

  const runAutomation = async (jobId) => {
    try {
      const res = await api.executeApplication(jobId, false);
      notify(`Workflow status: ${res.status}`, 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    }
  };

  const confirmSubmit = async (jobId) => {
    const ref = confirmRefs[jobId];
    if (!ref || !ref.trim()) {
      notify('Enter confirmation reference/receipt before marking submitted.', 'error');
      return;
    }
    try {
      await api.confirmApplicationSubmission(jobId, ref);
      notify(`Submission confirmed (${ref}) and synced to Excel.`, 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-extrabold text-[var(--text-main)]">{title}</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-0.5">{subtitle}</p>
      </div>

      {conn && (
        <div className="jobick-card p-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-sm font-bold text-[var(--text-main)]">{conn.display_name}</div>
            <p className="text-xs text-[var(--text-secondary)] mt-0.5">{conn.limitations_note}</p>
          </div>
          <div className="flex items-center gap-2">
            <StatusBadge status={conn.connection_status} />
            <StatusBadge status={conn.health_status} />
          </div>
        </div>
      )}

      {relevantJobs.length === 0 ? (
        <EmptyState
          icon={Building2}
          title={`No ${portalType === 'naukri' ? 'Naukri' : 'Company Career'} Applications Yet`}
          description="Opportunities from this channel appear here for individual approval, vacancy check, field prep, and confirmed submission."
        />
      ) : (
        <div className="space-y-4">
          {relevantJobs.map((j) => {
            const app = j.application;
            return (
              <div key={j.job_id} className="jobick-card p-5 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono text-[11px] font-bold text-[#6C5CE7]">{j.job_id}</span>
                      <StatusBadge status={j.status} />
                      {app && <StatusBadge status={`Approval: ${app.approval_status}`} />}
                      {app && <StatusBadge status={app.submission_mode} />}
                    </div>
                    <h3 className="text-base font-bold text-[var(--text-main)] mt-1">
                      {j.title} — {j.company}
                    </h3>
                    <p className="text-xs text-[var(--text-secondary)]">
                      {j.normalized_city} • Apply URL: {app?.application_url || j.original_url}
                    </p>
                  </div>
                  <MatchScoreIndicator match={j.match} />
                </div>

                {app?.pause_reason && (
                  <div className="p-3 rounded-xl bg-[#F5A623]/10 border border-[#F5A623]/30 text-xs text-[#C97B05] flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <span>{app.pause_reason}</span>
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border-color)]">
                  <button
                    onClick={() => onOpenJob(j)}
                    className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] cursor-pointer"
                  >
                    Inspect & Edit Package
                  </button>
                  <a
                    href={app?.application_url || j.original_url}
                    target="_blank"
                    rel="noreferrer"
                    className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[#4C8BF5] inline-flex items-center gap-1"
                  >
                    Open Application Page <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                  {app?.approval_status !== 'approved' && (
                    <button
                      onClick={() => onDecide(j.job_id, 'approve')}
                      className="h-9 px-3 rounded-xl bg-[#22B573] text-xs font-semibold text-white cursor-pointer"
                    >
                      Approve Individual Application
                    </button>
                  )}
                  <button
                    disabled={isStandby || app?.approval_status !== 'approved'}
                    title={isStandby ? 'Disabled in STANDBY MODE' : 'Run permitted ATS check & field prep'}
                    onClick={() => runAutomation(j.job_id)}
                    className="h-9 px-3 rounded-xl bg-[#6C5CE7] disabled:opacity-40 text-xs font-semibold text-white inline-flex items-center gap-1 cursor-pointer"
                  >
                    <PlayCircle className="w-3.5 h-3.5" /> Run Permitted Workflow
                  </button>
                </div>

                {app?.approval_status === 'approved' && j.status !== 'Application Submitted' && (
                  <div className="flex flex-wrap items-center gap-2 pt-2">
                    <input
                      type="text"
                      placeholder="Enter confirmation ID / receipt note after submitting..."
                      value={confirmRefs[j.job_id] || ''}
                      onChange={(e) => setConfirmRefs({ ...confirmRefs, [j.job_id]: e.target.value })}
                      className="jobick-input flex-1 min-w-56 h-9 px-3 text-xs"
                    />
                    <button
                      onClick={() => confirmSubmit(j.job_id)}
                      className="h-9 px-3.5 rounded-xl bg-[#22B573] text-xs font-semibold text-white cursor-pointer"
                    >
                      Confirm & Mark Submitted
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
