import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Users, Database, Server } from "lucide-react";
import { api } from "../services/api";
import StatusBadge from "../components/StatusBadge";

export default function Workers() {
  const [monitoring, setMonitoring] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadWorkers = useCallback(async () => {
    try {
      setError("");
      const data = await api.getMonitoring();
      setMonitoring(data);
    } catch (err) {
      setError(err.message || "Unable to load worker information.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadWorkers();
    const interval = setInterval(loadWorkers, 10000);
    return () => clearInterval(interval);
  }, [loadWorkers]);

  const workers = monitoring?.workers;
  const services = monitoring?.services;

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h1>Workers</h1>
          <p>Monitor worker availability and infrastructure health.</p>
        </div>
        <button className="refresh-button" onClick={loadWorkers}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {loading ? (
        <div className="placeholder">Loading worker information...</div>
      ) : (
        <>
          <div className="worker-summary">
            <div className="worker-summary-card">
              <Users size={20} />
              <span>Active workers</span>
              <strong>{workers?.active ?? "—"}</strong>
            </div>
            <div className="worker-summary-card">
              <Database size={20} />
              <span>Database</span>
              <StatusBadge status={services?.database || "unavailable"} />
            </div>
            <div className="worker-summary-card">
              <Server size={20} />
              <span>Redis</span>
              <StatusBadge status={services?.redis || "unavailable"} />
            </div>
          </div>

          <div className="section-heading">
            <h2>Registered worker processes</h2>
            <span className="muted-text">
              {workers?.worker_ids?.length ?? 0} worker IDs reported
            </span>
          </div>

          <div className="worker-panel">
            {!workers ? (
              <p className="empty-state">
                Worker information is currently unavailable.
              </p>
            ) : workers.worker_ids?.length ? (
              workers.worker_ids.map((workerId) => (
                <div className="worker-row" key={workerId}>
                  <div className="worker-avatar">
                    <Users size={17} />
                  </div>
                  <div className="worker-details">
                    <strong>{workerId}</strong>
                    <span>Worker heartbeat detected</span>
                  </div>
                  <StatusBadge status="healthy" />
                </div>
              ))
            ) : (
              <p className="empty-state">
                No active workers detected. Start a worker process to see it here.
              </p>
            )}
          </div>

          <p className="worker-note">
            Worker metrics refresh every 10 seconds. Individual CPU, memory,
            and throughput metrics are not currently exposed by the backend.
          </p>
        </>
      )}
    </div>
  );
}