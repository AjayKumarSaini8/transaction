import { useCallback, useEffect, useState } from "react";
import {
  approveBatch,
  fetchAuditLogs,
  fetchBatchDetail,
  fetchBatches,
  getApiDocsUrl,
} from "./api/client";
import AuditLogTable from "./components/AuditLogTable";
import BatchDetailModal from "./components/BatchDetailModal";
import BatchesTable from "./components/BatchesTable";
import DashboardStats from "./components/DashboardStats";
import UploadSection from "./components/UploadSection";

export default function App() {
  const [batches, setBatches] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [checkerName, setCheckerName] = useState("Checker");
  const [isLoading, setIsLoading] = useState(true);
  const [globalError, setGlobalError] = useState("");
  const [actionBanner, setActionBanner] = useState("");
  const [approvingBatchId, setApprovingBatchId] = useState(null);
  const [selectedBatch, setSelectedBatch] = useState(null);
  const [isDetailLoading, setIsDetailLoading] = useState(false);

  const refreshData = useCallback(async () => {
    try {
      setGlobalError("");
      const [batchesData, logsData] = await Promise.all([
        fetchBatches(),
        fetchAuditLogs(),
      ]);
      setBatches(batchesData);
      setAuditLogs(logsData);
    } catch (err) {
      setGlobalError(
        err.message || "Unable to connect to the FastAPI backend. Check VITE_API_BASE_URL."
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshData();
  }, [refreshData]);

  async function handleInspectBatch(batchId) {
    setIsDetailLoading(true);
    setSelectedBatch(null);
    try {
      const detail = await fetchBatchDetail(batchId);
      setSelectedBatch(detail);
    } catch (err) {
      setGlobalError(err.message || `Failed to load batch #${batchId}`);
    } finally {
      setIsDetailLoading(false);
    }
  }

  async function handleApproveBatch(batchId) {
    setApprovingBatchId(batchId);
    setGlobalError("");
    setActionBanner("");
    try {
      const res = await approveBatch(batchId, checkerName.trim() || "Checker");
      setActionBanner(res.message);
      await refreshData();
      if (selectedBatch && selectedBatch.id === batchId) {
        const updatedDetail = await fetchBatchDetail(batchId);
        setSelectedBatch(updatedDetail);
      }
    } catch (err) {
      setGlobalError(err.message || `Failed to approve batch #${batchId}`);
    } finally {
      setApprovingBatchId(null);
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div>
          <h1>Transaction Import &amp; Approval Portal</h1>
          <p className="subtitle">
            Maker-Checker CSV validation, batch authorization, and audit trail
          </p>
        </div>
        <div className="topbar-actions">
          <button type="button" className="btn btn-secondary" onClick={refreshData}>
            Refresh
          </button>
          <a
            className="btn btn-secondary"
            href={getApiDocsUrl()}
            target="_blank"
            rel="noreferrer"
          >
            Swagger Docs
          </a>
        </div>
      </header>

      <main className="main-content">
        {globalError && <div className="alert alert-error">{globalError}</div>}
        {actionBanner && <div className="alert alert-success">{actionBanner}</div>}

        <DashboardStats batches={batches} />

        <UploadSection onUploadSuccess={refreshData} />

        {isLoading ? (
          <section className="panel">
            <p className="empty-state">Loading batches and audit logs...</p>
          </section>
        ) : (
          <>
            <BatchesTable
              batches={batches}
              checkerName={checkerName}
              onCheckerNameChange={setCheckerName}
              onInspectBatch={handleInspectBatch}
              onApproveBatch={handleApproveBatch}
              approvingBatchId={approvingBatchId}
            />
            <AuditLogTable logs={auditLogs} />
          </>
        )}
      </main>

      <BatchDetailModal
        batch={selectedBatch}
        isLoading={isDetailLoading}
        onClose={() => setSelectedBatch(null)}
        onApproveBatch={handleApproveBatch}
        isApproving={selectedBatch ? approvingBatchId === selectedBatch.id : false}
      />
    </div>
  );
}
