import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  RefreshCw,
  Trash2,
  Upload,
} from 'lucide-react';
import { api } from '../api';

const PROFILE_VERIFIED_SKILLS = {
  PROFILE_01: [
    'Figma',
    'Framer',
    'Adobe XD',
    'Illustrator',
    'Photoshop',
    'Balsamiq',
    'User Research',
    'Information Architecture',
    'Wireframing',
    'High-Fidelity UI',
    'Design Systems',
    'Interactive Prototyping',
  ],
  PROFILE_02: [
    'SaaS Dashboard UX',
    'Complex Workflow Simplification',
    'User Research',
    'Interactive Prototyping',
  ],
};

function parseProfileHeader(profile) {
  const raw = profile.profile_name || profile.profile_code || '';
  const parts = raw.split(':');
  if (parts.length >= 2) {
    return {
      codeLabel: parts[0].trim(),
      titleLabel: parts.slice(1).join(':').trim(),
    };
  }
  return {
    codeLabel: profile.profile_code === 'PROFILE_02' ? 'PROFILE 02' : 'PROFILE 01',
    titleLabel: raw || 'Candidate Profile',
  };
}

function parseTargetRoles(targetRoleFocus) {
  return (targetRoleFocus || '')
    .split(',')
    .map((r) => r.trim())
    .filter(Boolean);
}

function ResumeStatusBadge({ status }) {
  const styles = {
    'Resume Uploaded': {
      bg: 'rgba(34, 181, 115, 0.12)',
      fg: '#198754',
      border: 'rgba(34, 181, 115, 0.3)',
      icon: CheckCircle2,
    },
    'Resume Processing': {
      bg: 'rgba(108, 92, 231, 0.12)',
      fg: '#6C5CE7',
      border: 'rgba(108, 92, 231, 0.3)',
      icon: Loader2,
    },
    'Resume Error': {
      bg: 'rgba(232, 93, 117, 0.12)',
      fg: '#D63B58',
      border: 'rgba(232, 93, 117, 0.3)',
      icon: AlertCircle,
    },
    'PDF Pending Upload': {
      bg: 'rgba(245, 166, 35, 0.14)',
      fg: '#B86E00',
      border: 'rgba(245, 166, 35, 0.35)',
      icon: Clock,
    },
  };
  const cfg = styles[status] || styles['PDF Pending Upload'];
  const Icon = cfg.icon;
  const spinning = status === 'Resume Processing';

  return (
    <span
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[12px] font-semibold border whitespace-nowrap"
      style={{ backgroundColor: cfg.bg, color: cfg.fg, borderColor: cfg.border }}
    >
      <Icon className={`w-3.5 h-3.5 shrink-0 ${spinning ? 'animate-spin' : ''}`} />
      <span>{status}</span>
    </span>
  );
}

export default function CandidateProfilesSection({ profiles = [], onRefresh, notify }) {
  const [uploadStates, setUploadStates] = useState({});
  const fileInputsRef = useRef({});

  const triggerPicker = (profileCode) => {
    const el = fileInputsRef.current[profileCode];
    if (el) {
      el.value = '';
      el.click();
    }
  };

  const handleFileSelected = async (profileCode, file) => {
    if (!file) return;
    setUploadStates((prev) => ({
      ...prev,
      [profileCode]: { state: 'processing', error: '' },
    }));
    try {
      const res = await api.uploadResume(profileCode, file);
      setUploadStates((prev) => ({
        ...prev,
        [profileCode]: { state: 'uploaded', error: '' },
      }));
      notify(`Uploaded ${res.resume_filename} (${res.extracted_chars} chars extracted)`, 'success');
      await onRefresh();
    } catch (err) {
      setUploadStates((prev) => ({
        ...prev,
        [profileCode]: { state: 'error', error: err.message || 'Resume upload failed.' },
      }));
      notify(err.message || 'Resume upload failed.', 'error');
    }
  };

  return (
    <section
      aria-label="Candidate Profiles"
      className="rounded-2xl p-4 sm:p-6 border border-[#E5E7EF] bg-[#F7F8FC] dark:bg-[var(--bg-muted)] dark:border-[var(--border-color)] space-y-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-[18px] sm:text-[19px] font-semibold text-[#252A34] dark:text-[var(--text-main)]">
            Candidate Profiles &amp; Resumes
          </h3>
          <p className="text-[13px] text-[#697386] dark:text-[var(--text-secondary)] mt-0.5">
            Two independent designer profiles grounded strictly in your verified portfolio and uploaded resumes
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-stretch">
        {profiles.map((p) => {
          const { codeLabel, titleLabel } = parseProfileHeader(p);
          const roles = parseTargetRoles(p.target_role_focus);
          const verifiedSkills = PROFILE_VERIFIED_SKILLS[p.profile_code] || p.skills || [];
          const localState = uploadStates[p.profile_code];
          const hasResume = Boolean(p.resume_filename);

          let uploadStatus = 'PDF Pending Upload';
          if (localState?.state === 'processing') {
            uploadStatus = 'Resume Processing';
          } else if (localState?.state === 'error') {
            uploadStatus = 'Resume Error';
          } else if (hasResume) {
            uploadStatus = 'Resume Uploaded';
          }

          return (
            <article
              key={p.profile_code}
              className="bg-white dark:bg-[var(--bg-card)] border border-[#E5E7EF] dark:border-[var(--border-color)] rounded-2xl p-6 sm:p-7 shadow-[0_2px_12px_rgba(37,42,52,0.04)] hover:shadow-[0_6px_20px_rgba(108,92,231,0.09)] hover:border-[#6C5CE7]/45 transition-all flex flex-col justify-between gap-6 min-w-0"
            >
              {/* Hidden File Input Preserving Existing Upload Functionality */}
              <input
                ref={(el) => {
                  fileInputsRef.current[p.profile_code] = el;
                }}
                type="file"
                accept=".pdf,.txt,.md"
                className="hidden"
                onChange={(e) => handleFileSelected(p.profile_code, e.target.files?.[0])}
              />

              <div className="space-y-5 min-w-0">
                {/* A. Profile Header */}
                <header className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 pb-4 border-b border-[#E5E7EF] dark:border-[var(--border-color)]">
                  <div className="space-y-1.5 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-md text-[11px] font-bold tracking-wider uppercase bg-[#6C5CE7]/10 text-[#6C5CE7]">
                        {codeLabel}
                      </span>
                      <ResumeStatusBadge status={uploadStatus} />
                    </div>
                    <h4 className="text-[18px] sm:text-[20px] font-semibold text-[#252A34] dark:text-[var(--text-main)] leading-snug break-words">
                      {titleLabel}
                    </h4>
                  </div>

                  <button
                    type="button"
                    disabled={uploadStatus === 'Resume Processing'}
                    onClick={() => triggerPicker(p.profile_code)}
                    className="w-full sm:w-auto h-10 px-4 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] disabled:opacity-60 text-[13px] font-semibold text-white inline-flex items-center justify-center gap-2 shrink-0 transition-colors cursor-pointer"
                  >
                    <Upload className="w-4 h-4" />
                    <span>{hasResume ? 'Replace PDF' : 'Upload PDF'}</span>
                  </button>
                </header>

                {/* B. Target Roles */}
                <section className="space-y-2.5">
                  <h5 className="text-[14px] font-semibold text-[#252A34] dark:text-[var(--text-main)]">
                    Target Roles
                  </h5>
                  <div className="flex flex-wrap gap-2">
                    {roles.map((role) => (
                      <span
                        key={role}
                        className="inline-flex items-center px-3 py-1 rounded-full text-[12.5px] font-medium bg-[#6C5CE7]/8 text-[#5544C9] dark:text-[#A59BFF] border border-[#6C5CE7]/20 break-words"
                      >
                        {role}
                      </span>
                    ))}
                  </div>
                </section>

                {/* C. Professional Summary */}
                <section className="space-y-2">
                  <h5 className="text-[14px] font-semibold text-[#252A34] dark:text-[var(--text-main)]">
                    Professional Summary
                  </h5>
                  <p className="text-[14px] font-normal text-[#697386] dark:text-[var(--text-secondary)] leading-relaxed">
                    {p.verified_summary}
                  </p>
                </section>

                {/* D. Skills and Focus Areas */}
                <section className="space-y-2.5">
                  <h5 className="text-[14px] font-semibold text-[#252A34] dark:text-[var(--text-main)]">
                    {p.profile_code === 'PROFILE_02' ? 'Verified Focus Areas' : 'Skills & Design Tools'}
                  </h5>
                  <div className="flex flex-wrap gap-2">
                    {verifiedSkills.map((skill) => (
                      <span
                        key={skill}
                        className="inline-flex items-center px-3 py-1.5 rounded-full text-[12.5px] font-medium bg-[#F7F8FC] dark:bg-[var(--bg-muted)] text-[#252A34] dark:text-[var(--text-main)] border border-[#E5E7EF] dark:border-[var(--border-color)]"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>
                </section>
              </div>

              {/* E. Resume Upload Section */}
              <footer className="rounded-xl p-4 bg-[#F7F8FC] dark:bg-[var(--bg-muted)] border border-[#E5E7EF] dark:border-[var(--border-color)] space-y-3">
                <div className="flex items-start justify-between gap-3 flex-wrap">
                  <div className="flex items-start gap-3 min-w-0">
                    <div className="w-10 h-10 rounded-xl bg-[#6C5CE7]/12 text-[#6C5CE7] flex items-center justify-center shrink-0">
                      <FileText className="w-5 h-5" />
                    </div>
                    <div className="min-w-0">
                      <div className="text-[14px] font-semibold text-[#252A34] dark:text-[var(--text-main)]">
                        Active Resume File
                      </div>
                      <div className="text-[13px] text-[#697386] dark:text-[var(--text-secondary)] truncate max-w-[260px] sm:max-w-[320px]">
                        {hasResume ? p.resume_filename : 'No PDF uploaded yet'}
                      </div>
                    </div>
                  </div>
                  <ResumeStatusBadge status={uploadStatus} />
                </div>

                {localState?.state === 'error' && localState.error && (
                  <p className="text-[13px] text-[#D63B58] font-medium">{localState.error}</p>
                )}

                <p className="text-[13px] text-[#697386] dark:text-[var(--text-secondary)] leading-snug">
                  {p.source_of_truth_notes}
                </p>

                <div className="flex flex-col sm:flex-row sm:items-center gap-2 pt-1">
                  <button
                    type="button"
                    disabled={uploadStatus === 'Resume Processing'}
                    onClick={() => triggerPicker(p.profile_code)}
                    className="w-full sm:w-auto h-9 px-3.5 rounded-xl border border-[#E5E7EF] dark:border-[var(--border-color)] bg-white dark:bg-[var(--bg-card)] hover:border-[#6C5CE7]/50 text-[13px] font-semibold text-[#252A34] dark:text-[var(--text-main)] inline-flex items-center justify-center gap-1.5 cursor-pointer"
                  >
                    {hasResume ? (
                      <>
                        <RefreshCw className="w-3.5 h-3.5 text-[#6C5CE7]" /> Replace Resume
                      </>
                    ) : (
                      <>
                        <Upload className="w-3.5 h-3.5 text-[#6C5CE7]" /> Upload PDF
                      </>
                    )}
                  </button>

                  {hasResume && (
                    <button
                      type="button"
                      disabled
                      title="To change your active resume, upload a new PDF via Replace Resume (database delete endpoint is disabled to preserve history)."
                      className="w-full sm:w-auto h-9 px-3.5 rounded-xl border border-[#E5E7EF] dark:border-[var(--border-color)] bg-white/60 dark:bg-[var(--bg-card)] text-[13px] font-semibold text-[#697386] opacity-60 cursor-not-allowed inline-flex items-center justify-center gap-1.5"
                    >
                      <Trash2 className="w-3.5 h-3.5" /> Remove
                    </button>
                  )}
                </div>
              </footer>
            </article>
          );
        })}
      </div>
    </section>
  );
}
