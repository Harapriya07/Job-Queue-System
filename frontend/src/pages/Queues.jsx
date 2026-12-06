
import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Layers3, Clock3, AlertTriangle } from "lucide-react";
import { api } from "../services/api";

const queueDefinitions = [
  { key: "high", name: "High Priority Queue", description: "Jobs requiring highest execution priority", color: "queue-high", icon: "↑" },
  { key: "medium", name: "Medium Priority Queue", description: "Standard background workloads", color: "queue-medium", icon: "—" },
  { key: "low", name: "Low Priority Queue", description: "Lower-priority background workloads", color: "queue-low", icon: "↓" },
  { key: "delayed", name: "Delayed Jobs", description: "Jobs waiting for their scheduled execution time", color: "queue-delayed", icon: "◷" },
  { key: "dead_letter", name: "Dead Letter Queue", description: "Jobs that exhausted their retry attempts", color: "queue-dead", icon: "!" },
];

export default function Queues() {
  const [monitoring, setMonitoring] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadQueues = useCallback(async () => {
    try {
      setError("");
      const data = await api.getMonitoring();
      setMonitoring(data);
    } catch (err) {
      setError(err.message || "Unable to load queue metrics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadQueues();
    const interval = setInterval(loadQueues, 10000);
    return () => clearInterval(interval);
  }, [loadQueues]);

  const queues = monitoring?.queues;

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h1>Queues</h1>
          <p>Monitor Redis queue depths and workload distribution.</p>
        </div>
        <button className="refresh-button" onClick={loadQueues}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {loading ? (
        <div className="placeholder">Loading queue metrics...</div>
      ) : (
        <>
          <div className="queue-summary">
            <div className="queue-summary-card">
              <Layers3 size={19} />
              <span>Total visible queue entries</span>
              <strong>
                {queues
                  ? (queues.high ?? 0) + (queues.medium ?? 0) + (queues.low ?? 0) +
                    (queues.delayed ?? 0) + (queues.dead_letter ?? 0)
                  : "—"}
              </strong>
            </div>
            <div className="queue-summary-card">
              <Clock3 size={19} />
              <span>Delayed jobs</span>
              <strong>{queues?.delayed ?? "—"}</strong>
            </div>
            <div className="queue-summary-card">
              <AlertTriangle size={19} />
              <span>Dead letter jobs</span>
              <strong>{queues?.dead_letter ?? "—"}</strong>
            </div>
          </div>

          <div className="section-heading">
            <h2>Queue distribution</h2>
            <span className="muted-text">Redis metrics</span>
          </div>

          <div className="queue-list">
            {queueDefinitions.map((queue) => {
              const count = queues?.[queue.key];
              return (
                <div className="queue-card" key={queue.key}>
                  <div className={`queue-symbol ${queue.color}`}>{queue.icon}</div>
                  <div className="queue-info">
                    <h3>{queue.name}</h3>
                    <p>{queue.description}</p>
                  </div>
                  <div className="queue-count">
                    <strong>{count ?? "—"}</strong>
                    <span>entries</span>
                  </div>
                </div>
              );
            })}
          </div>

          {!queues && (
            <div className="error-banner">
              Queue metrics are currently unavailable from the monitoring endpoint.
            </div>
          )}
        </>
      )}
    </div>
  );
}
