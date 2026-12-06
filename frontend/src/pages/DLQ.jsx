
import { useCallback, useEffect, useState } from "react";
import { RefreshCw, RotateCcw, AlertTriangle } from "lucide-react";
import { api } from "../services/api";
import StatusBadge from "../components/StatusBadge";

export default function DLQ() {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retrying, setRetrying] = useState(null);

  const loadDLQ = useCallback(async () => {
    try {
      setError("");
      const data = await api.getDeadLetterQueue();

      const details = await Promise.all(
        (data.jobs || []).map(async (id) => {
          try {
            return await api.getJob(id);
          } catch {
            return { id, unavailable: true };
          }
        })
      );

      setJobs(details);
    } catch (err) {
      setError(err.message || "Unable to load dead letter queue.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDLQ();
    const interval = setInterval(loadDLQ, 15000);
    return () => clearInterval(interval);
  }, [loadDLQ]);

  const handleRetry = async (id) => {
    if (!window.confirm(`Retry failed job #${id}?`)) return;

    try {
      setRetrying(id);
      await api.retryJob(id);
      await loadDLQ();
    } catch (err) {
      setError(err.message || "Unable to retry this job.");
    } finally {
      setRetrying(null);
    }
  };

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h1>Dead Letter Queue</h1>
          <p>Inspect jobs that have exhausted their retry attempts.</p>
        </div>
        <button className="refresh-button" onClick={loadDLQ}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="dlq-summary">
        <AlertTriangle size={21} />
        <div>
          <span>Jobs in dead letter queue</span>
          <strong>{loading ? "—" : jobs.length}</strong>
        </div>
      </div>

      <div className="section-heading">
        <h2>Failed jobs</h2>
        <span className="muted-text">Automatically refreshed every 15 seconds</span>
      </div>

      {loading ? (
        <div className="placeholder">Loading dead letter queue...</div>
      ) : jobs.length === 0 ? (
        <div className="empty-state dlq-empty">
          No jobs are currently in the dead letter queue.
        </div>
      ) : (
        <div className="table-container">
          <table className="jobs-table">
            <thead>
              <tr>
                <th>JOB ID</th>
                <th>TASK</th>
                <th>STATUS</th>
                <th>PRIORITY</th>
                <th>RETRIES</th>
                <th>ERROR</th>
                <th>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.id}>
                  <td>#{job.id}</td>
                  <td>{job.task || "Unavailable"}</td>
                  <td>
                    {job.unavailable ? (
                      <StatusBadge status="unavailable" />
                    ) : (
                      <StatusBadge status={job.status} />
                    )}
                  </td>
                  <td>{job.priority || "—"}</td>
                  <td>{job.retry_count ?? "—"}</td>
                  <td className="dlq-error-cell">
                    {job.error || (job.unavailable ? "Job details unavailable" : "—")}
                  </td>
                  <td>
                    <button
                      className="retry-button"
                      disabled={
                        job.unavailable ||
                        job.status !== "FAILED" ||
                        retrying === job.id
                      }
                      onClick={() => handleRetry(job.id)}
                    >
                      <RotateCcw size={13} />
                      {retrying === job.id ? "Retrying..." : "Retry"}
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
