
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, Send } from "lucide-react";
import { api } from "../services/api";

export default function CreateJob() {
  const navigate = useNavigate();
  const [task, setTask] = useState("");
  const [payload, setPayload] = useState('{\n  "message": "Hello Queue"\n}');
  const [priority, setPriority] = useState("MEDIUM");
  const [scheduledAt, setScheduledAt] = useState("");
  const [idempotencyKey, setIdempotencyKey] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    let parsedPayload;

    try {
      parsedPayload = JSON.parse(payload);
      if (!parsedPayload || Array.isArray(parsedPayload) || typeof parsedPayload !== "object") {
        throw new Error("Payload must be a JSON object.");
      }
    } catch (err) {
      setError(`Invalid JSON payload: ${err.message}`);
      return;
    }

    try {
      setLoading(true);

      const created = await api.createJob({
        task: task.trim(),
        payload: parsedPayload,
        priority,
        scheduled_at: scheduledAt ? new Date(scheduledAt).toISOString() : null,
        idempotency_key: idempotencyKey.trim() || null,
      });

      navigate(`/jobs/${created.id}`);
    } catch (err) {
      setError(err.message || "Unable to create job.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page-content">
      <button className="back-button" onClick={() => navigate("/jobs")}>
        <ArrowLeft size={16} /> Back to jobs
      </button>

      <div className="page-heading">
        <div>
          <h1>Create job</h1>
          <p>Submit a new background task to the queue system.</p>
        </div>
      </div>

      <form className="create-job-form" onSubmit={handleSubmit}>
        <section className="detail-card">
          <h2>Job configuration</h2>

          <label className="form-label">
            Task name <span>*</span>
            <input
              value={task}
              onChange={(e) => setTask(e.target.value)}
              placeholder="e.g. send_email"
              maxLength={200}
              required
            />
            <small>Enter a registered task name supported by your worker.</small>
          </label>

          <label className="form-label">
            Priority
            <select value={priority} onChange={(e) => setPriority(e.target.value)}>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>
          </label>

          <label className="form-label">
            JSON payload
            <textarea
              value={payload}
              onChange={(e) => setPayload(e.target.value)}
              rows={8}
              spellCheck="false"
              required
            />
            <small>Provide task arguments as a valid JSON object.</small>
          </label>
        </section>

        <section className="detail-card">
          <h2>Scheduling and reliability</h2>

          <label className="form-label">
            Scheduled execution
            <input
              type="datetime-local"
              value={scheduledAt}
              onChange={(e) => setScheduledAt(e.target.value)}
            />
            <small>Leave empty to make the job eligible for immediate processing.</small>
          </label>

          <label className="form-label">
            Idempotency key
            <input
              value={idempotencyKey}
              onChange={(e) => setIdempotencyKey(e.target.value)}
              placeholder="Optional unique request key"
              maxLength={255}
            />
            <small>Use the same key when safely retrying the same submission.</small>
          </label>
        </section>

        {error && <div className="error-banner">{error}</div>}

        <div className="form-actions">
          <button type="button" className="clear-button" onClick={() => navigate("/jobs")}>
            Cancel
          </button>
          <button type="submit" className="primary-button" disabled={loading}>
            <Send size={14} />
            {loading ? "Submitting..." : "Submit job"}
          </button>
        </div>
      </form>
    </div>
  );
}
