import React, { useState } from 'react';
import { api } from '../api';
import { ModalDialog, TabsBar } from './ui';

export default function ImportJobModal({ defaultSource = 'LinkedIn', onClose, onSuccess, notify }) {
  const [mode, setMode] = useState('manual');
  const [source, setSource] = useState(defaultSource);
  const [title, setTitle] = useState('');
  const [company, setCompany] = useState('');
  const [location, setLocation] = useState('Bangalore, Karnataka');
  const [originalUrl, setOriginalUrl] = useState('');
  const [experience, setExperience] = useState('3+ years');
  const [salary, setSalary] = useState('₹6.5–8 LPA');
  const [recruiterName, setRecruiterName] = useState('');
  const [recruiterEmail, setRecruiterEmail] = useState('');
  const [recruiterLinkedin, setRecruiterLinkedin] = useState('');
  const [description, setDescription] = useState('');
  const [alertHtml, setAlertHtml] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      if (mode === 'manual') {
        const res = await api.importManualJob({
          source,
          title,
          company,
          location,
          original_url: originalUrl,
          description,
          experience_required: experience,
          salary_text: salary,
          recruiter_name: recruiterName || null,
          recruiter_email: recruiterEmail || null,
          recruiter_linkedin: recruiterLinkedin || null,
        });
        notify(`Imported ${res.new_jobs} job(s), duplicates skipped: ${res.duplicates_skipped}`, 'success');
      } else {
        const res = await api.importAlertEmail({
          source,
          subject: `${source} Job Alert Import`,
          html_or_text: alertHtml,
        });
        notify(`Alert parsed: ${res.new_jobs} new job(s), ${res.rejected_location} rejected by city filter`, 'success');
      }
      onSuccess();
      onClose();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <ModalDialog open title="Import Job Listing or Authorised Alert Email" onClose={onClose} maxWidth="max-w-2xl">
      <div className="space-y-4">
        <TabsBar
          activeTab={mode}
          onChange={setMode}
          tabs={[
            { id: 'manual', label: 'Single Job URL / Details' },
            { id: 'alert', label: 'Paste Alert Email HTML' },
          ]}
        />

        <form onSubmit={submit} className="space-y-3">
          <div>
            <label className="text-xs font-semibold text-[var(--text-secondary)] block mb-1">Source</label>
            <select
              value={source}
              onChange={(e) => setSource(e.target.value)}
              className="jobick-input w-full h-10 px-3 text-xs"
            >
              {['LinkedIn', 'Naukri', 'Foundit', 'Indeed', 'Instahyre', 'Cutshort', 'Wellfound', 'Hirist', 'Glassdoor', 'Company Careers', 'Firecrawl'].map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>

          {mode === 'manual' ? (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <input required placeholder="Job Title (e.g. UI/UX Designer)" value={title} onChange={(e) => setTitle(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
                <input required placeholder="Company Name" value={company} onChange={(e) => setCompany(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <input required placeholder="Location (Bangalore or Chennai ONLY)" value={location} onChange={(e) => setLocation(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
                <input required placeholder="Original Job URL (https://...)" value={originalUrl} onChange={(e) => setOriginalUrl(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <input placeholder="Experience (e.g. 3+ years)" value={experience} onChange={(e) => setExperience(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
                <input placeholder="Salary (e.g. ₹6.5–8 LPA)" value={salary} onChange={(e) => setSalary(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                <input placeholder="Recruiter Name (optional)" value={recruiterName} onChange={(e) => setRecruiterName(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
                <input placeholder="Recruiter Email (if verified)" value={recruiterEmail} onChange={(e) => setRecruiterEmail(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
                <input placeholder="Recruiter LinkedIn URL" value={recruiterLinkedin} onChange={(e) => setRecruiterLinkedin(e.target.value)} className="jobick-input h-10 px-3 text-xs" />
              </div>
              <textarea required rows={4} placeholder="Paste full job description..." value={description} onChange={(e) => setDescription(e.target.value)} className="jobick-input w-full p-3 text-xs" />
            </>
          ) : (
            <textarea
              required
              rows={8}
              placeholder="Paste raw HTML from a LinkedIn, Naukri, Foundit, or Indeed job alert email..."
              value={alertHtml}
              onChange={(e) => setAlertHtml(e.target.value)}
              className="jobick-input w-full p-3 text-xs font-mono"
            />
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="h-9 px-4 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] cursor-pointer">
              Cancel
            </button>
            <button disabled={busy} type="submit" className="h-9 px-4 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] text-xs font-semibold text-white cursor-pointer">
              {busy ? 'Importing...' : 'Import & Run AI Match'}
            </button>
          </div>
        </form>
      </div>
    </ModalDialog>
  );
}
