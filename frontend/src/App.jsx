import React, { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import Sidebar, { NAV_ITEMS } from './components/Sidebar';
import Header from './components/Header';
import LoginScreen from './components/LoginScreen';
import JobDetailModal from './components/JobDetailModal';
import ImportJobModal from './components/ImportJobModal';
import { OverviewView, JobsDirectoryView } from './components/OverviewAndJobsViews';
import {
  LinkedInDMManagementView,
  LinkedInPostersView,
  LinkedInPostsView,
  MultiPortalSearchView,
  PortalApplicationsView,
} from './components/UpgradeViews';
import {
  ApplicationTrackerView,
  ApprovalQueueView,
  ExcelManagementView,
  FollowUpTrackerView,
  GmailDraftsView,
  LogsView,
  MonitoringView,
  RecruitersView,
  SettingsView,
} from './components/WorkflowViews';

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [theme, setTheme] = useState('light');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [globalSearch, setGlobalSearch] = useState('');

  const [authState, setAuthState] = useState({ checked: false, auth_required: false, authenticated: true, configured: true });
  const [masterControl, setMasterControl] = useState(null);
  const [overview, setOverview] = useState({});
  const [monitoring, setMonitoring] = useState({});
  const [jobs, setJobs] = useState([]);
  const [linkedinPosts, setLinkedinPosts] = useState([]);
  const [connections, setConnections] = useState([]);
  const [firecrawlStatus, setFirecrawlStatus] = useState(null);
  const [savedJobIds, setSavedJobIds] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [profiles, setProfiles] = useState([]);
  const [recruiters, setRecruiters] = useState([]);
  const [dms, setDms] = useState([]);
  const [gmailDrafts, setGmailDrafts] = useState([]);
  const [gmailStatus, setGmailStatus] = useState({});
  const [excelInfo, setExcelInfo] = useState({});
  const [logs, setLogs] = useState([]);
  const [settingsData, setSettingsData] = useState(null);

  const [selectedJob, setSelectedJob] = useState(null);
  const [importSource, setImportSource] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState(null);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  const notify = useCallback((message, type = 'info') => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 4500);
  }, []);

  const loadAll = useCallback(
    async (openJobId = null) => {
      try {
        const auth = await api.getAuthStatus();
        setAuthState({ checked: true, ...auth });
        if (auth.auth_required && !auth.authenticated) {
          setLoading(false);
          return;
        }
        const [mc, ov, mon, jb, lp, cn, fc, sv, nt, pr, rec, dm, gd, gs, ex, lg, st] = await Promise.all([
          api.getMasterControl(),
          api.getOverview(),
          api.getMonitoringStatus(),
          api.getJobs({ sort_by: 'score' }),
          api.getLinkedInPosts(),
          api.getConnections(),
          api.getFirecrawlStatus(),
          api.getSavedJobIds(),
          api.getNotifications(),
          api.getProfiles(),
          api.getRecruiters(),
          api.getLinkedInDMs(),
          api.getGmailDrafts(),
          api.getGmailStatus(),
          api.getExcelInfo(),
          api.getMonitoringLogs(),
          api.getSettings(),
        ]);
        setMasterControl(mc);
        setOverview(ov);
        setMonitoring(mon);
        setJobs(jb);
        setLinkedinPosts(lp || []);
        setConnections(cn || []);
        setFirecrawlStatus(fc);
        setSavedJobIds(sv?.saved_job_ids || []);
        setNotifications(nt || []);
        setProfiles(pr);
        setRecruiters(rec);
        setDms(dm);
        setGmailDrafts(gd);
        setGmailStatus(gs);
        setExcelInfo(ex);
        setLogs(lg);
        setSettingsData(st);
        if (openJobId) {
          const refreshed = jb.find((x) => x.job_id === openJobId);
          if (refreshed) setSelectedJob(refreshed);
        }
      } catch (err) {
        if (err.status === 401) {
          setAuthState((prev) => ({ ...prev, checked: true, auth_required: true, authenticated: false }));
        } else {
          notify(`Backend connection error: ${err.message}`, 'error');
        }
      } finally {
        setLoading(false);
      }
    },
    [notify]
  );

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleToggleSave = async (jobId) => {
    try {
      const res = await api.toggleSaveJob(jobId);
      setSavedJobIds(res.saved_job_ids || []);
      notify(res.is_saved ? `Saved ${jobId}` : `Removed ${jobId} from saved jobs`, 'success');
    } catch (err) {
      notify(err.message, 'error');
    }
  };

  const handleRunDiscovery = async (sources = null) => {
    setBusy(true);
    try {
      const res = await api.runDiscovery(sources);
      const totalNew = (res.results || []).reduce((acc, r) => acc + (r.new_jobs_saved || 0), 0);
      notify(`Discovery complete (${res.run_id}): ${totalNew} new Bangalore/Chennai job(s) added.`, 'success');
      await loadAll();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handlePrepare = async (jobId) => {
    setBusy(true);
    try {
      await api.prepareApplication(jobId);
      notify(`Application package prepared for ${jobId}.`, 'success');
      await loadAll();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleDecide = async (jobId, decision) => {
    setBusy(true);
    try {
      await api.decideApplication(jobId, { decision });
      notify(`Decision '${decision}' saved for ${jobId}.`, 'success');
      await loadAll();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleSyncExcel = async () => {
    setBusy(true);
    try {
      await api.syncExcel();
      notify('Excel workbook synchronized (10 worksheets in Ramesh_AI_Job_Tracker.xlsx).', 'success');
      await loadAll();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const currentLabel = NAV_ITEMS.find((n) => n.id === activeTab)?.label || 'Overview';

  if (authState.checked && authState.auth_required && !authState.authenticated) {
    return (
      <LoginScreen
        configMissing={authState.configured === false}
        onSuccess={() => {
          setLoading(true);
          loadAll();
        }}
      />
    );
  }

  const renderContent = () => {
    switch (activeTab) {
      case 'overview':
        return (
          <OverviewView
            overview={overview}
            monitoring={monitoring}
            masterControl={masterControl}
            jobs={jobs}
            savedJobIds={savedJobIds}
            notifications={notifications}
            loading={loading}
            busy={busy}
            onToggleSave={handleToggleSave}
            onRunDiscovery={handleRunDiscovery}
            onOpenJob={setSelectedJob}
            onPrepare={handlePrepare}
            onRefresh={() => loadAll()}
            onOpenConfig={() => setActiveTab('settings')}
            onNavigate={setActiveTab}
            notify={notify}
          />
        );
      case 'monitoring':
        return (
          <MonitoringView
            masterControl={masterControl}
            monitoring={monitoring}
            overview={overview}
            firecrawlStatus={firecrawlStatus}
            onRefresh={() => loadAll()}
            onOpenConfig={() => setActiveTab('settings')}
            notify={notify}
          />
        );
      case 'multi-portal':
        return (
          <MultiPortalSearchView
            jobs={jobs}
            savedJobIds={savedJobIds}
            masterControl={masterControl}
            monitoring={monitoring}
            firecrawlStatus={firecrawlStatus}
            externalSearch={globalSearch}
            onToggleSave={handleToggleSave}
            onOpenJob={setSelectedJob}
            onOpenImport={setImportSource}
            onRunSource={handleRunDiscovery}
            onPrepare={handlePrepare}
            onDecide={handleDecide}
            onRefresh={() => loadAll()}
            notify={notify}
            busy={busy}
          />
        );
      case 'all-jobs':
        return (
          <JobsDirectoryView
            title="All Jobs"
            subtitle="Unified view across all 10 authorised portals"
            sourceFilter="All"
            jobs={jobs}
            savedJobIds={savedJobIds}
            masterControl={masterControl}
            externalSearch={globalSearch}
            onToggleSave={handleToggleSave}
            onOpenJob={setSelectedJob}
            onOpenImport={setImportSource}
            onRunSource={handleRunDiscovery}
            onPrepare={handlePrepare}
            onDecide={handleDecide}
            busy={busy}
          />
        );
      case 'linkedin-posts':
        return <LinkedInPostsView posts={linkedinPosts} connections={connections} onRefresh={() => loadAll()} notify={notify} />;
      case 'linkedin-posters':
        return <LinkedInPostersView posts={linkedinPosts} />;
      case 'recruiters':
        return (
          <RecruitersView
            recruiters={recruiters}
            dms={dms}
            gmailDrafts={gmailDrafts}
            onRefresh={() => loadAll()}
            notify={notify}
          />
        );
      case 'ai-matching':
        return (
          <JobsDirectoryView
            title="AI Job Matching"
            subtitle="Profile 01 (UI/UX Product Designer) vs Profile 02 (AI Product Designer) match analysis"
            sourceFilter="All"
            jobs={jobs}
            savedJobIds={savedJobIds}
            masterControl={masterControl}
            externalSearch={globalSearch}
            onToggleSave={handleToggleSave}
            onOpenJob={setSelectedJob}
            onOpenImport={setImportSource}
            onRunSource={handleRunDiscovery}
            onPrepare={handlePrepare}
            onDecide={handleDecide}
            busy={busy}
          />
        );
      case 'approval':
        return (
          <ApprovalQueueView
            jobs={jobs}
            connections={connections}
            onOpenJob={setSelectedJob}
            onDecide={handleDecide}
            onNavigate={setActiveTab}
            notify={notify}
          />
        );
      case 'tracker':
        return (
          <ApplicationTrackerView
            jobs={jobs}
            onOpenJob={setSelectedJob}
            onRefresh={() => loadAll()}
            notify={notify}
          />
        );
      case 'linkedin-dms':
        return (
          <LinkedInDMManagementView
            dms={dms}
            connections={connections}
            onRefresh={() => loadAll()}
            notify={notify}
          />
        );
      case 'naukri-apps':
        return (
          <PortalApplicationsView
            title="Naukri Applications"
            subtitle="Individual approval, authorised Naukri handoff & confirmation tracking"
            portalType="naukri"
            jobs={jobs}
            connections={connections}
            masterControl={masterControl}
            onOpenJob={setSelectedJob}
            onDecide={handleDecide}
            onRefresh={() => loadAll()}
            notify={notify}
          />
        );
      case 'company-apps':
        return (
          <PortalApplicationsView
            title="Company Website Applications"
            subtitle="Universal ATS & career website assistant with CAPTCHA/OTP pause detection & individual approval"
            portalType="company_careers"
            jobs={jobs}
            connections={connections}
            masterControl={masterControl}
            onOpenJob={setSelectedJob}
            onDecide={handleDecide}
            onRefresh={() => loadAll()}
            notify={notify}
          />
        );
      case 'gmail-drafts':
        return (
          <GmailDraftsView
            drafts={gmailDrafts}
            gmailStatus={gmailStatus}
            onRefresh={() => loadAll()}
            notify={notify}
          />
        );
      case 'follow-ups':
        return <FollowUpTrackerView jobs={jobs} onRefresh={() => loadAll()} notify={notify} />;
      case 'excel':
        return <ExcelManagementView excelInfo={excelInfo} onSync={handleSyncExcel} busy={busy} />;
      case 'logs':
        return <LogsView logs={logs} firecrawlStatus={firecrawlStatus} />;
      case 'settings':
        return (
          <SettingsView
            profiles={profiles}
            settingsData={settingsData}
            gmailStatus={gmailStatus}
            connections={connections}
            publicDiscoveryOnly={Boolean(masterControl?.readiness?.public_discovery_only ?? true)}
            onRefresh={() => loadAll()}
            notify={notify}
          />
        );
      default:
        return null;
    }
  };

  return (
    <div className="min-h-screen flex bg-[var(--bg-page)] text-[var(--text-main)]">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        pendingCount={overview.pending_approval || 0}
        collapsed={sidebarCollapsed}
        setCollapsed={setSidebarCollapsed}
        mobileOpen={mobileSidebarOpen}
        setMobileOpen={setMobileSidebarOpen}
        publicDiscoveryOnly={Boolean(masterControl?.readiness?.public_discovery_only ?? true)}
      />

      <div className="flex-1 min-w-0 flex flex-col min-h-screen">
        <Header
          currentLabel={currentLabel}
          globalSearch={globalSearch}
          setGlobalSearch={setGlobalSearch}
          onSearchSubmit={() => setActiveTab('multi-portal')}
          masterControl={masterControl}
          notifications={notifications}
          theme={theme}
          toggleTheme={() => setTheme((t) => (t === 'light' ? 'dark' : 'light'))}
          authStatus={authState}
          onLogout={async () => {
            await api.logout();
            setAuthState((prev) => ({ ...prev, authenticated: false }));
          }}
          onNavigate={setActiveTab}
          onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
        />

        <main className="flex-1 p-4 sm:p-6 max-w-[1600px] w-full mx-auto">{renderContent()}</main>
      </div>

      {selectedJob && (
        <JobDetailModal
          job={selectedJob}
          publicDiscoveryOnly={Boolean(masterControl?.readiness?.public_discovery_only ?? true)}
          onClose={() => setSelectedJob(null)}
          onRefresh={(jobId) => loadAll(jobId)}
          notify={notify}
        />
      )}

      {importSource && (
        <ImportJobModal
          defaultSource={importSource}
          onClose={() => setImportSource(null)}
          onSuccess={() => loadAll()}
          notify={notify}
        />
      )}

      {toast && (
        <div
          className="fixed bottom-5 right-5 z-50 px-4 py-3 rounded-xl text-xs font-semibold shadow-xl border"
          style={{
            backgroundColor: toast.type === 'error' ? '#E85D75' : '#22B573',
            borderColor: 'transparent',
            color: '#FFFFFF',
          }}
        >
          {toast.message}
        </div>
      )}
    </div>
  );
}
