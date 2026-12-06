
const statusStyles = {
  QUEUED: "status-queued",
  RUNNING: "status-running",
  COMPLETED: "status-completed",
  FAILED: "status-failed",
  CANCELLED: "status-cancelled",
  HIGH: "status-high",
  MEDIUM: "status-medium",
  LOW: "status-low",
  healthy: "status-completed",
  degraded: "status-failed",
  unavailable: "status-failed",
};

export default function StatusBadge({ status }) {
  const value = String(status || "UNKNOWN").toUpperCase();

  return (
    <span className={`status-badge ${statusStyles[value] || "status-default"}`}>
      <span className="status-dot" />
      {value}
    </span>
  );
}
