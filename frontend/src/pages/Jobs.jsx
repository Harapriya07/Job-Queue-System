
import { useEffect, useState, useCallback } from "react";
import { Search, RefreshCw, ChevronLeft, ChevronRight } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { api } from "../services/api";
import StatusBadge from "../components/StatusBadge";

const PAGE_SIZE = 10;

export default function Jobs() {
  const navigate = useNavigate();
  const [jobs, setJobs] = useState([]);
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadJobs = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const params = new URLSearchParams({
        limit: String(PAGE_SIZE),
        offset: String(offset),
        sort_by: "created_at",
        sort_order: "desc",
      });

      if (status) params.set("status", status);
      if (priority) params.set("priority", priority);

      const data = await api.getJobs(`?${params.toString()}`);
      setJobs(data);
    } catch (err) {
      setError(err.message || "Unable to load jobs.");
    } finally {
      setLoading(false);
    }
  }, [status, priority, offset]);

  useEffect(() => {
    loadJobs();
  }, [loadJobs]);

  const filteredJobs = jobs.filter((job) =>
    String(job.id).includes(search) ||
    job.task.toLowerCase().includes(search.toLowerCase())
  );

  function resetFilters() {
    setStatus("");
    setPriority("");
    setSearch("");
    setOffset(0);
  }

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h1>Jobs</h1>
          <p>View, filter and manage submitted background jobs.</p>
        </div>
        <button className="primary-button" onClick={() => navigate("/jobs/create")}>
          + Create job
        </button>
      </div>

      <div className="jobs-toolbar">
        <div className="jobs-search">
          <Search size={16} />
          <input
            placeholder="Search by job ID or task..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <select value={status} onChange={(e) => { setStatus(e.target.value); setOffset(0); }}>
          <option value="">All statuses</option>
          {["QUEUED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"].map((s) =>
            <option key={s} value={s}>{s}</option>
          )}
        </select>

        <select value={priority} onChange={(e) => { setPriority(e.target.value); setOffset(0); }}>
          <option value="">All priorities</option>
          {["HIGH", "MEDIUM", "LOW"].map((p) =>
            <option key={p} value={p}>{p}</option>
          )}
        </select>

        <button className="icon-button toolbar-refresh" onClick={loadJobs} title="Refresh">
          <RefreshCw size={17} />
        </button>
        <button className="clear-button" onClick={resetFilters}>Reset</button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="table-container">
        <table>
          <thead>
            <tr>
              <th>JOB ID</th>
              <th>TASK</th>
              <th>PRIORITY</th>
              <th>STATUS</th>
              <th>RETRIES</th>
              <th>WORKER</th>
              <th>CREATED</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan="8" className="empty-state">Loading jobs...</td></tr>
            ) : filteredJobs.length === 0 ? (
              <tr><td colSpan="8" className="empty-state">No matching jobs found.</td></tr>
            ) : filteredJobs.map((job) => (
              <tr key={job.id}>
                <td className="job-id">#{job.id}</td>
                <td className="task-name">{job.task}</td>
                <td><StatusBadge status={job.priority} /></td>
                <td><StatusBadge status={job.status} /></td>
                <td>{job.retry_count}/{job.max_retries}</td>
                <td>{job.worker_id || "—"}</td>
                <td>{job.created_at ? new Date(job.created_at).toLocaleString() : "—"}</td>
                <td>
                  <button className="view-button" onClick={() => navigate(`/jobs/${job.id}`)}>
                    View
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="pagination">
        <span>Showing {jobs.length ? offset + 1 : 0}–{offset + jobs.length} records on this page</span>
        <div>
          <button disabled={offset === 0 || loading} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>
            <ChevronLeft size={16} /> Previous
          </button>
          <button disabled={jobs.length < PAGE_SIZE || loading} onClick={() => setOffset(offset + PAGE_SIZE)}>
            Next <ChevronRight size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}
