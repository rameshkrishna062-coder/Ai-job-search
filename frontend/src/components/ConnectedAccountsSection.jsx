import React, { useState } from 'react';
import { ExternalLink, Link2Off, RefreshCw, ShieldCheck } from 'lucide-react';
import { api } from '../api';
import { StatusBadge } from './ui';

function LinkedInLogo() {
  return (
    <div className="w-10 h-10 rounded-xl bg-[#0A66C2] text-white flex items-center justify-center shrink-0 shadow-sm">
      <svg className="w-5 h-5 fill-current" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M19 3a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14m-.5 15.5v-5.3a3.26 3.26 0 0 0-3.26-3.26c-.85 0-1.84.52-2.28 1.3v-1.11h-2.79v8.37h2.79v-4.93c0-.77.62-1.4 1.39-1.4a1.4 1.4 0 0 1 1.4 1.4v4.93h2.75M6.88 8.56a1.68 1.68 0 0 0 1.68-1.68c0-.93-.75-1.69-1.68-1.69a1.69 1.69 0 0 0-1.69 1.69c0 .93.76 1.68 1.69 1.68m1.39 9.94v-8.37H5.5v8.37h2.77z" />
      </svg>
    </div>
  );
}

function NaukriLogo() {
  return (
    <div className="w-10 h-10 rounded-xl bg-[#275DF5] text-white flex items-center justify-center font-extrabold text-base shrink-0 shadow-sm">
      N
    </div>
  );
}

const LINKEDIN_PERMISSION_LABELS = [
  ['linkedin_account_authentication', 'LinkedIn account authentication'],
  ['profile_access', 'Profile access'],
  ['public_job_post_discovery', 'Public job-post discovery'],
  ['linkedin_messaging', 'LinkedIn messaging'],
  ['job_application_integrations', 'Job application integrations'],
];

export default function ConnectedAccountsSection({ connections = [], onRefresh, notify }) {
  const [naukriEmail, setNaukriEmail] = useState('');
  const [naukriLabel, setNaukriLabel] = useState('');
  const [busy, setBusy] = useState(false);

  const liConn = connections.find((c) => c.portal_code === 'linkedin') || {};
  const nkConn = connections.find((c) => c.portal_code === 'naukri') || {};

  const liPerms = liConn.permission_details || {};
  const nkPerms = nkConn.permission_details || {};

  const handleConnectLinkedIn = async () => {
    setBusy(true);
    try {
      const res = await api.startLinkedInOAuth();
      window.open(res.auth_url, '_blank');
      notify('Opened official LinkedIn OAuth 2.0 authorization window.', 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleDisconnectLinkedIn = async () => {
    setBusy(true);
    try {
      await api.disconnectLinkedIn();
      notify('LinkedIn account disconnected and encrypted token removed.', 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleStartNaukri = async () => {
    setBusy(true);
    try {
      const res = await api.startNaukriHandoff();
      window.open(res.login_url, '_blank');
      notify('Opened Naukri login in your browser. Confirm session below after signing in.', 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmNaukri = async () => {
    setBusy(true);
    try {
      await api.connectNaukri({
        account_label: naukriLabel || 'Naukri Browser Session (User-Controlled)',
        account_email: naukriEmail || null,
      });
      notify('Naukri browser handoff & alert configuration saved (Standby Mode).', 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleDisconnectNaukri = async () => {
    setBusy(true);
    try {
      await api.disconnectNaukri();
      setNaukriEmail('');
      setNaukriLabel('');
      notify('Naukri connection disconnected.', 'success');
      onRefresh();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-extrabold text-[var(--text-main)] flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-[#6C5CE7]" /> Connected Accounts
          </h3>
          <p className="text-xs text-[var(--text-secondary)]">
            Tokens encrypted at rest (Fernet) • Never requests or stores LinkedIn or Naukri passwords in plaintext
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        {/* A. LinkedIn Account Connection Card */}
        <div className="jobick-card p-5 space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <LinkedInLogo />
              <div>
                <h4 className="text-sm font-bold text-[var(--text-main)]">LinkedIn Account</h4>
                <p className="text-[11px] text-[var(--text-secondary)]">Official OAuth 2.0 • Encrypted Token Storage</p>
              </div>
            </div>
            <StatusBadge status={liConn.connection_status || 'Not Connected'} />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
            <div>
              <span className="text-[11px] text-[var(--text-secondary)] block">Connected Account Name</span>
              <span className="font-semibold text-[var(--text-main)]">{liConn.account_label || 'Not connected'}</span>
            </div>
            <div>
              <span className="text-[11px] text-[var(--text-secondary)] block">Authorised Email</span>
              <span className="font-semibold text-[var(--text-main)]">{liConn.account_email || 'Not authorised'}</span>
            </div>
            <div>
              <span className="text-[11px] text-[var(--text-secondary)] block">Connection Date</span>
              <span className="font-semibold text-[var(--text-main)]">
                {liConn.last_connected_at ? new Date(liConn.last_connected_at).toLocaleString() : 'Never'}
              </span>
            </div>
            <div>
              <span className="text-[11px] text-[var(--text-secondary)] block">Token Expiry &amp; Reconnection</span>
              <span className="font-semibold text-[var(--text-main)]">
                {liConn.reconnection_required
                  ? 'Reconnection Required'
                  : liConn.token_expires_at
                  ? `Expires ${new Date(liConn.token_expires_at).toLocaleDateString()}`
                  : 'No active token'}
              </span>
            </div>
          </div>

          {/* 5 Separate Permission Statuses */}
          <div className="space-y-2">
            <div className="text-xs font-bold text-[var(--text-main)]">Permission Status</div>
            <div className="space-y-1.5">
              {LINKEDIN_PERMISSION_LABELS.map(([key, label]) => (
                <div
                  key={key}
                  className="flex items-center justify-between px-3 py-2 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] text-xs"
                >
                  <span className="text-[var(--text-main)] font-medium">{label}</span>
                  <StatusBadge status={liPerms[key] || 'Restricted'} />
                </div>
              ))}
            </div>
          </div>

          {liConn.error_message && (
            <div className="p-2.5 rounded-xl bg-[#E85D75]/10 border border-[#E85D75]/30 text-xs text-[#E85D75]">
              {liConn.error_message}
            </div>
          )}

          <div className="text-[11px] text-[var(--text-secondary)] space-y-0.5">
            <p>{liConn.limitations_note}</p>
            <p>
              Local Redirect URI: <code className="font-mono">{liConn.local_redirect_uri || liConn.redirect_uri}</code>
            </p>
            <p>
              Production Redirect URI: <code className="font-mono">{liConn.production_redirect_uri}</code>
            </p>
          </div>

          <div className="flex flex-wrap gap-2 pt-2 border-t border-[var(--border-color)]">
            <button
              disabled={busy}
              onClick={handleConnectLinkedIn}
              className="h-9 px-4 rounded-xl bg-[#0A66C2] hover:opacity-90 disabled:opacity-50 text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              {liConn.reconnection_required ? 'Reconnect LinkedIn' : 'Connect LinkedIn'}
            </button>
            {liConn.token_present && (
              <button
                disabled={busy}
                onClick={handleDisconnectLinkedIn}
                className="h-9 px-3.5 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] hover:bg-[var(--bg-hover)] text-xs font-semibold text-[#E85D75] inline-flex items-center gap-1.5 cursor-pointer"
              >
                <Link2Off className="w-3.5 h-3.5" /> Disconnect Account
              </button>
            )}
          </div>
        </div>

        {/* B. Naukri Account Connection Card */}
        <div className="jobick-card p-5 space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <NaukriLogo />
              <div>
                <h4 className="text-sm font-bold text-[var(--text-main)]">Naukri Account</h4>
                <p className="text-[11px] text-[var(--text-secondary)]">
                  User-Controlled Browser Handoff &amp; Gmail Alerts (No Password Stored)
                </p>
              </div>
            </div>
            <StatusBadge status={nkConn.connection_status || 'Not Connected'} />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs p-3.5 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)]">
            <div>
              <span className="text-[11px] text-[var(--text-secondary)] block">Session / Profile Label</span>
              <span className="font-semibold text-[var(--text-main)]">{nkConn.account_label || 'Not connected'}</span>
            </div>
            <div>
              <span className="text-[11px] text-[var(--text-secondary)] block">Authorised Email</span>
              <span className="font-semibold text-[var(--text-main)]">{nkConn.account_email || 'Not provided'}</span>
            </div>
            <div className="sm:col-span-2">
              <span className="text-[11px] text-[var(--text-secondary)] block">Last Connection Check</span>
              <span className="font-semibold text-[var(--text-main)]">
                {nkConn.last_checked_at ? new Date(nkConn.last_checked_at).toLocaleString() : 'Never'}
              </span>
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="text-xs font-bold text-[var(--text-main)]">Integration Capability Status</div>
            {Object.entries(nkPerms).map(([k, v]) => (
              <div
                key={k}
                className="flex items-center justify-between px-3 py-2 rounded-xl bg-[var(--bg-muted)] border border-[var(--border-color)] text-xs"
              >
                <span className="text-[var(--text-main)] font-medium capitalize">{k.replace(/_/g, ' ')}</span>
                <StatusBadge status={v} />
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <input
              type="text"
              placeholder="Profile Label (e.g. Ramesh Naukri)"
              value={naukriLabel}
              onChange={(e) => setNaukriLabel(e.target.value)}
              className="jobick-input h-9 px-3 text-xs"
            />
            <input
              type="email"
              placeholder="Naukri Email (optional, no password)"
              value={naukriEmail}
              onChange={(e) => setNaukriEmail(e.target.value)}
              className="jobick-input h-9 px-3 text-xs"
            />
          </div>

          <p className="text-[11px] text-[var(--text-secondary)]">{nkConn.limitations_note}</p>

          <div className="flex flex-wrap gap-2 pt-2 border-t border-[var(--border-color)]">
            <button
              disabled={busy}
              onClick={handleStartNaukri}
              className="h-9 px-4 rounded-xl bg-[#275DF5] hover:opacity-90 disabled:opacity-50 text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
            >
              <ExternalLink className="w-3.5 h-3.5" /> Connect Naukri (Browser Login)
            </button>
            <button
              disabled={busy}
              onClick={handleConfirmNaukri}
              className="h-9 px-3.5 rounded-xl bg-[#6C5CE7] hover:bg-[#5544C9] text-xs font-semibold text-white cursor-pointer"
            >
              Confirm Browser Session
            </button>
            {(nkConn.account_label || nkConn.connection_status !== 'Not Connected') && (
              <button
                disabled={busy}
                onClick={handleDisconnectNaukri}
                className="h-9 px-3.5 rounded-xl border border-[var(--border-color)] bg-[var(--bg-muted)] text-xs font-semibold text-[#E85D75] inline-flex items-center gap-1.5 cursor-pointer"
              >
                <Link2Off className="w-3.5 h-3.5" /> Disconnect
              </button>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
