import React, { useState } from 'react';
import {
  CheckCircle2,
  ClipboardCheck,
  Cloud,
  Pause,
  Play,
  Power,
  Settings2,
  ShieldAlert,
  Square,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import { ModalDialog, StatusBadge } from './ui';

export default function MasterControlBanner({
  masterControl,
  monitoring,
  overview,
  onRefresh,
  onOpenConfig,
  notify,
  compact = false,
}) {
  const [showActivateModal, setShowActivateModal] = useState(false);
  const [phrase, setPhrase] = useState('');
  const [busy, setBusy] = useState(false);

  if (!masterControl) return null;

  const mode = masterControl.system_mode || 'standby';
  const isStandby = mode === 'standby' || mode === 'stopped';
  const isPaused = mode === 'paused';
  const isActive = mode === 'active';
  const checks = masterControl.readiness?.checks || [];
  const missing = masterControl.readiness?.missing_items || [];
  const moduleActivations = masterControl.readiness?.module_activations || {};
  const componentStatuses = monitoring?.component_statuses || [];
  const cloudVerifiedActive = Boolean(masterControl.cloud_24x7_active || monitoring?.cloud_24x7_active);

  const runAction = async (fn, successMsg) => {
    setBusy(true);
    try {
      await fn();
      notify(successMsg, 'success');
      await onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const submitActivation = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.activateSystem(phrase);
      setShowActivateModal(false);
      setPhrase('');
      notify('Automation explicitly activated.', 'success');
      await onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <div
        className="jobick-card p-5"
        style={{
          borderColor: isActive
            ? 'rgba(34, 181, 115, 0.45)'
            : isPaused
            ? 'rgba(245, 166, 35, 0.5)'
            : 'rgba(245, 166, 35, 0.45)',
        }}
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3.5">
            <div
              className="w-11 h-11 rounded-2xl flex items-center justify-center shrink-0"
              style={{
                backgroundColor: isActive ? 'rgba(34, 181, 115, 0.14)' : 'rgba(245, 166, 35, 0.15)',
                color: isActive ? '#22B573' : '#D98A0C',
              }}
            >
              <ShieldAlert className="w-5 h-5" />
            </div>
            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                Live Job Monitoring & Master Control
              </div>
              <div className="text-base font-extrabold text-[var(--text-main)] mt-0.5">
                {masterControl.status_banner}
              </div>
              <p className="text-xs text-[var(--text-secondary)] mt-1 max-w-2xl">
                {isStandby
                  ? 'System is safely in STANDBY. No live job searches, background workers, scheduled jobs, or external outreach are running.'
                  : isPaused
                  ? 'Monitoring is paused. Resume or Stop All Automation anytime.'
                  : 'Authorised discovery active. Individual applications, LinkedIn DMs, and Gmail sends still require your explicit approval.'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              disabled={busy}
              onClick={() =>
                runAction(() => api.prepareSystem(), 'System prepared & 14-sheet Excel workbook verified (Standby Mode).')
              }
              className="h-9 px-3.5 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] disabled:opacity-50 text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
            >
              <ClipboardCheck className="w-3.5 h-3.5" /> Prepare System
            </button>
            <button
              disabled={busy}
              onClick={onOpenConfig}
              className="h-9 px-3.5 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] text-xs font-semibold text-[var(--text-main)] inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Settings2 className="w-3.5 h-3.5" /> Review Configuration
            </button>
            <button
              disabled={busy || !masterControl.can_activate || isActive}
              onClick={() => setShowActivateModal(true)}
              title={
                !masterControl.can_activate
                  ? `Disabled until required checks pass: ${missing.join(', ')}`
                  : 'Activate Automation'
              }
              className="h-9 px-3.5 rounded-xl bg-[#22B573] hover:opacity-90 disabled:bg-[var(--bg-muted)] disabled:text-[var(--text-secondary)] disabled:border disabled:border-[var(--border-color)] disabled:cursor-not-allowed text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Power className="w-3.5 h-3.5" /> Activate Automation
            </button>
            <button
              disabled={busy || isStandby || isPaused}
              onClick={() => runAction(() => api.pauseSystem(), 'Monitoring paused.')}
              className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] disabled:opacity-40 text-xs font-semibold text-[#D98A0C] inline-flex items-center gap-1 cursor-pointer"
            >
              <Pause className="w-3.5 h-3.5" /> Pause Monitoring
            </button>
            <button
              disabled={busy || !isPaused}
              onClick={() => runAction(() => api.resumeSystem(), 'Monitoring resumed.')}
              className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] disabled:opacity-40 text-xs font-semibold text-[#4C8BF5] inline-flex items-center gap-1 cursor-pointer"
            >
              <Play className="w-3.5 h-3.5" /> Resume
            </button>
            <button
              disabled={busy || isStandby}
              onClick={() => runAction(() => api.stopAllAutomation(), 'All automation stopped and returned to STANDBY.')}
              className="h-9 px-3 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] disabled:opacity-40 text-xs font-semibold text-[#E85D75] inline-flex items-center gap-1 cursor-pointer"
            >
              <Square className="w-3.5 h-3.5" /> Stop Automation
            </button>
          </div>
        </div>

        {/* Monitoring Metadata Strip */}
        {monitoring && (
          <div className="mt-4 pt-3.5 border-t border-[var(--border-color)] grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 text-xs">
            <div className="p-2.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Last Successful Search</div>
              <div className="font-semibold text-[var(--text-main)] mt-0.5 truncate">
                {monitoring.last_successful_search
                  ? new Date(monitoring.last_successful_search).toLocaleString()
                  : 'Not run (Standby)'}
              </div>
            </div>
            <div className="p-2.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Next Scheduled Search</div>
              <div className="font-semibold text-[var(--text-main)] mt-0.5 truncate">
                {monitoring.next_scheduled_search
                  ? new Date(monitoring.next_scheduled_search).toLocaleString()
                  : 'Not scheduled'}
              </div>
            </div>
            <div className="p-2.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Active / Accessible Sources</div>
              <div className="font-semibold text-[var(--text-main)] mt-0.5">
                {(() => {
                  const acc = monitoring.source_accessibility || {};
                  const entries = Object.values(acc);
                  if (!entries.length) return isStandby ? 'Standby' : '11 Portals';
                  const readyCount = entries.filter(
                    (s) => s.accessibility === 'Accessible' || (s.accessibility || '').startsWith('Public Discovery')
                  ).length;
                  return `${readyCount} / ${entries.length} Accessible (${isStandby ? 'Standby' : 'Active'})`;
                })()}
              </div>
            </div>
            <div className="p-2.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">Jobs Discovered Today</div>
              <div className="font-semibold text-[var(--text-main)] mt-0.5">{overview?.jobs_found_today ?? 0}</div>
            </div>
            <div className="p-2.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
              <div className="text-[11px] text-[var(--text-secondary)]">24/7 Cloud Monitoring</div>
              <div className="font-semibold text-[var(--text-main)] mt-0.5">
                {cloudVerifiedActive ? 'Verified Active (24/7)' : 'Not Verified Active'}
              </div>
            </div>
          </div>
        )}

        {/* 9 Separate Cloud & Integration Component Statuses */}
        {!compact && componentStatuses.length > 0 && (
          <div className="mt-4 pt-3.5 border-t border-[var(--border-color)] space-y-2">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--text-secondary)] flex items-center gap-1.5">
                <Cloud className="w-3.5 h-3.5 text-[#6C5CE7]" /> Cloud, Worker &amp; Integration Statuses
              </div>
              <span className="text-[11px] text-[var(--text-secondary)]">
                Mode: <strong className="text-[var(--text-main)]">{monitoring?.monitoring_mode || 'local'}</strong>
              </span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
              {componentStatuses.map((item) => (
                <div
                  key={item.id}
                  className="p-2.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] flex items-start justify-between gap-2"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-bold text-[var(--text-main)] truncate">{item.label}</div>
                    <div className="text-[11px] text-[var(--text-secondary)] truncate mt-0.5" title={item.detail}>
                      {item.detail}
                    </div>
                  </div>
                  <StatusBadge status={item.status} />
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 5 Separated Module Activation Requirements */}
        {!compact && Object.keys(moduleActivations).length > 0 ? (
          <div className="mt-4 pt-3.5 border-t border-[var(--border-color)] space-y-2">
            <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              Separated Module Activation Gates
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-2.5">
              {Object.entries(moduleActivations).map(([modKey, mod]) => (
                <div
                  key={modKey}
                  className="p-3 rounded-xl border text-xs space-y-1.5"
                  style={{
                    backgroundColor: mod.ready ? 'rgba(34, 181, 115, 0.06)' : 'var(--bg-muted)',
                    borderColor: mod.ready ? 'rgba(34, 181, 115, 0.28)' : 'var(--border-color)',
                  }}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-bold text-[var(--text-main)]">{mod.title}</span>
                    {mod.ready ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-[#22B573] shrink-0 mt-0.5" />
                    ) : (
                      <XCircle className="w-3.5 h-3.5 text-[#F5A623] shrink-0 mt-0.5" />
                    )}
                  </div>
                  <div className="text-[11px] font-semibold text-[var(--text-main)]">{mod.status}</div>
                  <div className="text-[11px] text-[var(--text-secondary)] leading-snug">{mod.requires_text}</div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          !compact && (
            <div className="mt-3 pt-3 border-t border-[var(--border-color)] grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
              {checks.map((c) => (
                <div
                  key={c.id}
                  className="px-3 py-2 rounded-xl border text-[11px] font-medium flex items-center gap-2"
                  style={{
                    backgroundColor: c.passed ? 'rgba(34, 181, 115, 0.08)' : 'var(--bg-muted)',
                    borderColor: c.passed ? 'rgba(34, 181, 115, 0.3)' : 'var(--border-color)',
                    color: c.passed ? '#22B573' : 'var(--text-secondary)',
                  }}
                >
                  {c.passed ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-[#22B573] shrink-0" />
                  ) : (
                    <XCircle className="w-3.5 h-3.5 text-[#F5A623] shrink-0" />
                  )}
                  <span className="truncate">{c.label}</span>
                </div>
              ))}
            </div>
          )
        )}
      </div>

      <ModalDialog
        open={showActivateModal}
        title="Explicit Final Confirmation Required"
        onClose={() => setShowActivateModal(false)}
        maxWidth="max-w-md"
      >
        <form onSubmit={submitActivation} className="space-y-4">
          <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
            To activate live job discovery and scheduled monitoring, type the exact confirmation phrase below:
          </p>
          <div className="p-3 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] text-xs font-mono font-bold text-[#22B573] select-all">
            {masterControl.activation_phrase_required}
          </div>
          <input
            required
            type="text"
            placeholder="Type exact confirmation phrase..."
            value={phrase}
            onChange={(e) => setPhrase(e.target.value)}
            className="jobick-input w-full h-10 px-3 text-xs"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowActivateModal(false)}
              className="h-9 px-4 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[var(--text-main)] cursor-pointer"
            >
              Cancel (Stay in Standby)
            </button>
            <button
              disabled={busy}
              type="submit"
              className="h-9 px-4 rounded-xl bg-[#22B573] hover:opacity-90 text-xs font-semibold text-white cursor-pointer"
            >
              Confirm & Activate
            </button>
          </div>
        </form>
      </ModalDialog>
    </>
  );
}
