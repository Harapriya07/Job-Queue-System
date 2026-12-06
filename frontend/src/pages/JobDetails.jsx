
import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, RefreshCw, XCircle } from "lucide-react";
import { api } from "../services/api";
import StatusBadge from "../components/StatusBadge";

export default function JobDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionLoading, setActionLoading] = useState(false);

  const loadJob = useCallback(async () => {
    try {
      setError("");
      const data = await api.getJob(id);
      setJob(data);
    } catch (err) {
      setError(err.message || "Unable to load job.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadJob();
  }, [loadJob]);

  async function performAction(action) {
    const message = action === "retry"
      ? "Retry this failed job?"
      : "Cancel this queued job?";

    if (!window.confirm(message)) return;

    try {
      setActionLoading(true);
      setError("");

      if (action === "retry") await api.retryJob(id);
      else await api.cancelJob(id);

      await loadJob();
    } catch (err) {
      setError(err.message || `Unable to ${action} job.`);
    } finally {
      setActionLoading(false);
    }
  }

  if (loading) return <div className="page-content">Loading job...</div>;

  if (!job) {
    return (
      <div className="page-content">
        <button className="back-button" onClick={() => navigate("/jobs")}>
          <ArrowLeft size={16} /> Back to jobs
        </button>
        <div className="error-banner">{error || "Job not found."}</div>
      </div>
    );
  }

  return (
    <div className="page-content">
      <button className="back-button" onClick={() => navigate("/jobs")}>
        <ArrowLeft size={16} /> Back to jobs
      </button>

      <div className="page-heading job-detail-heading">
        <div>
          <h1>Job #{job.id}</h1>
          <p>Inspect job configuration, execution status and results.</p>
        </div>

        <div className="detail-actions">
          {job.status === "FAILED" && (
            <button className="primary-button" disabled={actionLoading} onClick={() => performAction("retry")}>
              <RefreshCw size={14} /> Retry job
            </button>
          )}
          {job.status === "QUEUED" && (
            <button className="danger-button" disabled={actionLoading} onClick={() => performAction("cancel")}>
              <XCircle size={14} /> Cancel job
            </button>
          )}
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="detail-grid">
        <section className="detail-card">
          <h2>Job information</h2>
          <div className="detail-row"><span>Job ID</span><strong>#{job.id}</strong></div>
          <div className="detail-row"><span>Task</span><strong>{job.task}</strong></div>
          <div className="detail-row"><span>Status</span><StatusBadge status={job.status} /></div>
          <div className="detail-row"><span>Priority</span><StatusBadge status={job.priority} /></div>
          <div className="detail-row"><span>Worker ID</span><strong>{job.worker_id || "—"}</strong></div>
          <div className="detail-row"><span>Retry count</span><strong>{job.retry_count} / {job.max_retries}</strong></div>
        </section>

        <section className="detail-card">
          <h2>Execution timeline</h2>
          <div className="detail-row"><span>Created at</span><strong>{job.created_at ? new Date(job.created_at).toLocaleString() : "—"}</strong></div>
          <div className="detail-row"><span>Completed at</span><strong>{job.completed_at ? new Date(job.completed_at).toLocaleString() : "—"}</strong></div>
        </section>

        <section className="detail-card full-width">
          <h2>Payload</h2>
          <pre className="json-view">{JSON.stringify(job.payload ?? {}, null, 2)}</pre>
        </section>

        <section className="detail-card full-width">
          <h2>Execution result</h2>
          <pre className="json-view">{JSON.stringify(job.result ?? null, null, 2)}</pre>
        </section>

        <section className="detail-card full-width">
          <h2>Error information</h2>
          <pre className="json-view">{job.error_message || "No error recorded."}</pre>
        </section>
      </div>
    </div>
  );
}
