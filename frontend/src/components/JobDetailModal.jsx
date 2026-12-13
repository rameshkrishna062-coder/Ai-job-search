import React, { useState } from 'react';
import {
  CheckCircle2,
  Copy,
  ExternalLink,
  Linkedin,
  Mail,
  Send,
  Sparkles,
  X,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import { MatchScoreIndicator, StatusBadge } from './ui';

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

export default function JobDetailModal({ job, publicDiscoveryOnly = true, onClose, onRefresh, notify }) {
  const [busy, setBusy] = useState(false);
  const [coverLetter, setCoverLetter] = useState(job.application?.cover_letter || '');
  const [emailTo, setEmailTo] = useState(job.gmail_draft?.to_email || job.recruiter_email || '');
  const [emailSubject, setEmailSubject] = useState(job.gmail_draft?.subject || '');
  const [emailBody, setEmailBody] = useState(job.gmail_draft?.body || '');
  const [dmBody, setDmBody] = useState(job.linkedin_dm?.message_body || '');
  const [dmUrl, setDmUrl] = useState(job.linkedin_dm?.linkedin_url || job.recruiter_linkedin || '');

  const match = job.match;

  const runAction = async (fn, msg) => {
    setBusy(true);
    try {
      await fn();
      if (msg) notify(msg, 'success');
      await onRefresh(job.job_id);
    } catch (e) {
      notify(e.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const copyText = async (text, label) => {
    await navigator.clipboard.writeText(text || '');
    notify(`${label} copied to clipboard.`, 'success');
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[2px] flex items-center justify-center p-4">
      <div className="jobick-card w-full max-w-5xl max-h-[92vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="p-5 border-b border-[var(--border-color)] flex items-start justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="px-2.5 py-0.5 text-[11px] font-mono font-bold rounded-lg bg-[var(--bg-muted)] border border-[var(--border-color)] text-[var(--text-main)]">
                {job.job_id}
              </span>
              <StatusBadge status={job.source} />
              <StatusBadge status={job.normalized_city} />
              <select
                value={job.status}
                disabled={busy}
                onChange={(e) => runAction(() => api.updateJobStatus(job.job_id, e.target.value), 'Status updated')}
                className="jobick-input h-8 px-2.5 text-xs font-semibold cursor-pointer"
              >
                {STATUS_OPTIONS.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>
            <h2 className="text-xl font-extrabold text-[var(--text-main)]">{job.title}</h2>
            <p className="text-xs text-[var(--text-secondary)]">
              {job.company} • {job.location} • Exp: {job.experience_required} • Salary: {job.salary_text}
              {job.posted_date ? ` • Posted: ${job.posted_date}` : ''}
              {job.last_checked_at ? ` • Verified: ${new Date(job.last_checked_at).toLocaleDateString()}` : ''}
            </p>
            {(job.required_skills || []).length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {job.required_skills.slice(0, 10).map((sk) => (
                  <span key={sk} className="px-2 py-0.5 rounded-full bg-[var(--bg-muted)] border border-[var(--border-color)] text-[10px] font-semibold text-[var(--text-secondary)]">
                    {sk}
                  </span>
                ))}
              </div>
            )}
          </div>
          <div className="flex items-center gap-2 shrink-0 flex-wrap">
            {job.apply_url && job.apply_url !== job.original_url && (
              <a
                href={job.apply_url}
                target="_blank"
                rel="noreferrer"
                className="h-9 px-3.5 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] text-xs font-semibold text-white inline-flex items-center gap-1.5"
              >
                Direct Apply URL <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
            <a
              href={job.original_url}
              target="_blank"
              rel="noreferrer"
              className="h-9 px-3.5 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1.5"
            >
              Open Original Job <ExternalLink className="w-3.5 h-3.5" />
            </a>
            <button onClick={onClose} className="p-2 rounded-xl hover:bg-[var(--bg-hover)] text-[var(--text-secondary)] cursor-pointer">
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {/* AI Match Panel */}
          <section className="p-4 rounded-2xl bg-[var(--bg-muted)] border border-[var(--border-color)] space-y-4">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-[#6C5CE7]" />
                <h3 className="text-sm font-bold text-[var(--text-main)]">AI Profile Matching (Profile 01 vs Profile 02)</h3>
              </div>
              <div className="flex items-center gap-2">
                <button
                  disabled={busy}
                  onClick={() => runAction(() => api.analyzeJob(job.job_id), 'AI match re-evaluated')}
                  className="h-8 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] hover:bg-[var(--bg-hover)] text-xs font-semibold text-[var(--text-main)] cursor-pointer"
                >
                  Re-run AI Match
                </button>
                {!publicDiscoveryOnly && (
                  <button
                    disabled={busy}
                    onClick={() => runAction(() => api.prepareApplication(job.job_id), 'Application package prepared')}
                    className="h-8 px-3.5 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] text-xs font-semibold text-white cursor-pointer"
                  >
                    Prepare Application
                  </button>
                )}
              </div>
            </div>

            {match ? (
              <div className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div className="jobick-card p-3.5">
                    <div className="text-[11px] font-medium text-[var(--text-secondary)] mb-1.5">Best Match Result</div>
                    <MatchScoreIndicator match={match} />
                    <div className="text-[11px] text-[var(--text-secondary)] mt-2">Engine: {match.engine_used}</div>
                  </div>
                  <div className="jobick-card p-3.5">
                    <div className="text-[11px] font-medium text-[var(--text-secondary)]">Profile 01: UI/UX Product Designer</div>
                    <div className="text-xl font-extrabold text-[#22B573] mt-1">{match.profile_01_score}%</div>
                    {match.recommended_profile === 'PROFILE_01' && (
                      <StatusBadge status="Selected Resume" />
                    )}
                  </div>
                  <div className="jobick-card p-3.5">
                    <div className="text-[11px] font-medium text-[var(--text-secondary)]">Profile 02: AI Product Designer</div>
                    <div className="text-xl font-extrabold text-[#4C8BF5] mt-1">{match.profile_02_score}%</div>
                    {match.recommended_profile === 'PROFILE_02' && (
                      <StatusBadge status="Selected Resume" />
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
                  {Object.entries(match.breakdown || {}).map(([k, val]) => (
                    <div key={k} className="jobick-card p-2.5">
                      <div className="flex justify-between text-[11px] text-[var(--text-main)] capitalize font-medium">
                        <span>{k.replace(/_/g, ' ')}</span>
                        <span className="font-bold">{val}%</span>
                      </div>
                      <div className="h-1.5 bg-[var(--bg-muted)] rounded-full mt-1.5 overflow-hidden">
                        <div className="h-full bg-[#6C5CE7] rounded-full" style={{ width: `${val}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed">{match.reasoning}</p>
              </div>
            ) : (
              <p className="text-xs text-[var(--text-secondary)]">Not analyzed yet. Click "Re-run AI Match".</p>
            )}
          </section>

          {publicDiscoveryOnly ? (
            <section className="p-4 rounded-2xl bg-[var(--bg-muted)] border border-[var(--border-color)] text-xs text-[var(--text-secondary)]">
              <strong className="text-[var(--text-main)]">Public Job Discovery + Excel Only Mode:</strong>{' '}
              Application submission, LinkedIn messaging, and HR email sending are disabled for this phase. Use{' '}
              <strong>Open Original Job</strong> or <strong>Direct Apply URL</strong> above to inspect the live vacancy,
              or export <code className="font-mono">Ramesh_AI_Job_Tracker.xlsx</code> from Excel Management.
            </section>
          ) : (
            <>
              {/* Application Approval & Cover Letter */}
          <section className="p-4 rounded-2xl bg-[var(--bg-muted)] border border-[var(--border-color)] space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <h3 className="text-sm font-bold text-[var(--text-main)]">Application Preparation & Approval Gate</h3>
              <div className="flex items-center gap-2">
                <button
                  disabled={busy}
                  onClick={() =>
                    runAction(
                      () => api.decideApplication(job.job_id, { decision: 'approve', cover_letter: coverLetter }),
                      'Application Approved!'
                    )
                  }
                  className="h-8 px-3 rounded-xl bg-[#22B573] hover:opacity-90 text-xs font-semibold text-white inline-flex items-center gap-1 cursor-pointer"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" /> Approve Application
                </button>
                <button
                  disabled={busy}
                  onClick={() =>
                    runAction(
                      () => api.decideApplication(job.job_id, { decision: 'reject' }),
                      'Application Rejected'
                    )
                  }
                  className="h-8 px-3 rounded-xl bg-[#E85D75] hover:opacity-90 text-xs font-semibold text-white inline-flex items-center gap-1 cursor-pointer"
                >
                  <XCircle className="w-3.5 h-3.5" /> Reject
                </button>
                {job.application?.approval_status === 'approved' && (
                  <button
                    disabled={busy}
                    onClick={() =>
                      runAction(
                        () => api.decideApplication(job.job_id, { decision: 'mark_submitted' }),
                        'Marked as Application Submitted'
                      )
                    }
                    className="h-8 px-3 rounded-xl bg-[#4C8BF5] hover:opacity-90 text-xs font-semibold text-white cursor-pointer"
                  >
                    Mark Submitted
                  </button>
                )}
              </div>
            </div>

            {job.application ? (
              <div className="space-y-3">
                <div className="text-xs text-[var(--text-secondary)] flex items-center gap-2 flex-wrap">
                  <span>Approval Status:</span>
                  <StatusBadge status={job.application.approval_status} />
                  <span>
                    • Resume: <strong className="text-[#6C5CE7]">{job.application.selected_resume_filename || job.application.selected_profile_code}</strong>
                  </span>
                </div>
                <textarea
                  rows={5}
                  value={coverLetter}
                  onChange={(e) => setCoverLetter(e.target.value)}
                  className="jobick-input w-full p-3 text-xs bg-[var(--bg-card)]"
                />
                <div className="flex justify-end">
                  <button
                    onClick={() => copyText(coverLetter, 'Cover letter')}
                    className="h-8 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Copy className="w-3.5 h-3.5" /> Copy Cover Letter
                  </button>
                </div>
              </div>
            ) : (
              <p className="text-xs text-[var(--text-secondary)]">Click "Prepare Application" above to generate cover letter, form answers, LinkedIn DM, and Gmail draft.</p>
            )}
          </section>

          {/* LinkedIn DM & Gmail Draft */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <section className="p-4 rounded-2xl bg-[var(--bg-muted)] border border-[var(--border-color)] space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-[var(--text-main)] flex items-center gap-1.5">
                  <Linkedin className="w-4 h-4 text-[#4C8BF5]" /> LinkedIn Recruiter DM Draft
                </h3>
                {dmUrl && (
                  <a href={dmUrl} target="_blank" rel="noreferrer" className="text-xs font-semibold text-[#6C5CE7] hover:underline flex items-center gap-1">
                    Open Profile <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
              <input
                type="text"
                placeholder="Recruiter LinkedIn URL (https://linkedin.com/in/...)"
                value={dmUrl}
                onChange={(e) => setDmUrl(e.target.value)}
                className="jobick-input w-full h-9 px-3 text-xs bg-[var(--bg-card)]"
              />
              <textarea
                rows={6}
                value={dmBody}
                onChange={(e) => setDmBody(e.target.value)}
                className="jobick-input w-full p-2.5 text-xs bg-[var(--bg-card)]"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  disabled={!dmBody}
                  onClick={() => copyText(dmBody, 'LinkedIn DM')}
                  className="h-8 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1 cursor-pointer"
                >
                  <Copy className="w-3.5 h-3.5" /> Copy Message
                </button>
                {job.linkedin_dm && (
                  <button
                    disabled={busy}
                    onClick={() =>
                      runAction(
                        () => api.updateLinkedInDM(job.job_id, { linkedin_url: dmUrl, message_body: dmBody, status: 'Sent Manually' }),
                        'Marked as Sent Manually'
                      )
                    }
                    className="h-8 px-3 rounded-xl bg-[#4C8BF5] text-xs font-semibold text-white cursor-pointer"
                  >
                    Mark Sent Manually
                  </button>
                )}
              </div>
            </section>

            <section className="p-4 rounded-2xl bg-[var(--bg-muted)] border border-[var(--border-color)] space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-[var(--text-main)] flex items-center gap-1.5">
                  <Mail className="w-4 h-4 text-[#E85D75]" /> HR Gmail Draft
                </h3>
                <StatusBadge status={job.gmail_draft?.status || 'Not prepared'} />
              </div>
              <input
                type="email"
                placeholder="Verified Recruiter Email (never guessed)"
                value={emailTo}
                onChange={(e) => setEmailTo(e.target.value)}
                className="jobick-input w-full h-9 px-3 text-xs bg-[var(--bg-card)]"
              />
              <input
                type="text"
                placeholder="Email Subject"
                value={emailSubject}
                onChange={(e) => setEmailSubject(e.target.value)}
                className="jobick-input w-full h-9 px-3 text-xs bg-[var(--bg-card)]"
              />
              <textarea
                rows={4}
                value={emailBody}
                onChange={(e) => setEmailBody(e.target.value)}
                className="jobick-input w-full p-2.5 text-xs bg-[var(--bg-card)]"
              />
              {job.gmail_draft && (
                <div className="flex flex-wrap gap-2">
                  <button
                    disabled={busy}
                    onClick={() =>
                      runAction(
                        () => api.updateGmailDraft(job.job_id, { to_email: emailTo, subject: emailSubject, body: emailBody }),
                        'Draft saved locally'
                      )
                    }
                    className="h-8 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] text-xs font-semibold text-[var(--text-main)] cursor-pointer"
                  >
                    Save Edits
                  </button>
                  <button
                    disabled={busy || !emailTo}
                    onClick={() =>
                      runAction(async () => {
                        await api.updateGmailDraft(job.job_id, { to_email: emailTo, subject: emailSubject, body: emailBody });
                        await api.saveToGmailDraft(job.job_id);
                      }, 'Saved as real Gmail Draft!')
                    }
                    className="h-8 px-3 rounded-xl bg-[#6C5CE7] disabled:opacity-40 text-xs font-semibold text-white cursor-pointer"
                  >
                    Open / Save Gmail Draft
                  </button>
                  <button
                    disabled={busy || !emailTo}
                    onClick={() =>
                      runAction(async () => {
                        await api.updateGmailDraft(job.job_id, { to_email: emailTo, subject: emailSubject, body: emailBody });
                        await api.approveAndSendGmail(job.job_id);
                      }, 'Approved & Sent via Gmail API!')
                    }
                    className="h-8 px-3 rounded-xl bg-[#22B573] disabled:opacity-40 text-xs font-semibold text-white inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Send className="w-3.5 h-3.5" /> Approve & Send
                  </button>
                </div>
              )}
            </section>
          </div>
          </>
          )}

          <section className="p-4 rounded-2xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
            <h3 className="text-sm font-bold text-[var(--text-main)] mb-2">Full Job Description</h3>
            <p className="text-xs text-[var(--text-secondary)] whitespace-pre-wrap leading-relaxed">{job.description}</p>
          </section>
        </div>
      </div>
    </div>
  );
}
