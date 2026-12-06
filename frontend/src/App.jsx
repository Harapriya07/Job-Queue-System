import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import Workers from "./pages/Workers";
import DLQ from "./pages/DLQ";
import Queues from "./pages/Queues";
import CreateJob from "./pages/CreateJob";
import JobDetails from "./pages/JobDetails";
import Jobs from "./pages/Jobs";
import { useEffect } from "react";
import { Activity, CheckCircle2, Clock3, AlertCircle, RefreshCw } from "lucide-react";
import { api } from "./services/api";
import StatusBadge from "./components/StatusBadge";
import StatCard from "./components/StatCard";
import { useState } from "react";
import { NavLink, Routes, Route, Navigate } from "react-router-dom";
import {
  LayoutDashboard, BriefcaseBusiness, ListChecks,
  Users, AlertTriangle, Plus, Menu, Search, Bell
} from "lucide-react";

const navigation = [
  { label: "Overview", path: "/", icon: LayoutDashboard },
  { label: "Jobs", path: "/jobs", icon: BriefcaseBusiness },
  { label: "Queues", path: "/queues", icon: ListChecks },
  { label: "Workers", path: "/workers", icon: Users },
  { label: "Dead Letter Queue", path: "/dlq", icon: AlertTriangle },
];

function Sidebar({ open, close }) {
  return (
    <aside className={`sidebar ${open ? "sidebar-open" : ""}`}>
      <div className="brand">
        <div className="brand-icon">JQ</div>
        <div>
          <h2>Queue Console</h2>
          <span>JOB MANAGEMENT</span>
        </div>
      </div>

      <div className="nav-label">WORKLOAD MANAGEMENT</div>
      <nav>
        {navigation.map(({ label, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            className={({ isActive }) => isActive ? "nav-link active" : "nav-link"}
            onClick={close}
          >
            <Icon size={18} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-bottom">
        <div className="system-indicator">
          <span className="online-dot" />
          <span>Queue system</span>
          <strong>API</strong>
        </div>
        <small>Reliable Job Queue System</small>
      </div>
    </aside>
  );
}

function Header({ onMenu }) {
  return (
    <header className="topbar">
      <button className="icon-button mobile-menu" onClick={onMenu}>
        <Menu size={20} />
      </button>
      <div className="breadcrumb">Job Queue System <span>/</span> Console</div>
      <div className="topbar-actions">
        <div className="search-box">
          <Search size={16} />
          <span>Search jobs...</span>
          <kbd>⌘ K</kbd>
        </div>
        <button className="icon-button"><Bell size={19} /></button>
        <div className="avatar">HQ</div>
      </div>
    </header>
  );
}

function Placeholder({ title }) {
  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h1>{title}</h1>
          <p>Monitor and manage your job queue infrastructure.</p>
        </div>
      </div>
      <div className="placeholder">
        <h3>{title}</h3>
        <p>This section will be connected to the backend API.</p>
      </div>
    </div>
  );
}


function Overview() {
  const [stats, setStats] = useState(null);
  const [monitoring, setMonitoring] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadDashboard() {
    try {
      setError("");
      const [statsData, monitoringData, jobsData] = await Promise.all([
        api.getStats(),
        api.getMonitoring(),
        api.getJobs("?limit=8&sort_by=created_at&sort_order=desc"),
      ]);

      setStats(statsData);
      setMonitoring(monitoringData);
      setJobs(jobsData);
    } catch (err) {
      setError(err.message || "Unable to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
    const interval = setInterval(loadDashboard, 10000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return <div className="page-content">Loading dashboard...</div>;
  }

  const cards = [
    { label: "Total Jobs", value: stats?.total, icon: Activity, color: "blue", description: "All recorded jobs" },
    { label: "Queued", value: stats?.queued, icon: Clock3, color: "orange", description: "Waiting for execution" },
    { label: "Running", value: stats?.running, icon: RefreshCw, color: "purple", description: "Currently processing" },
    { label: "Completed", value: stats?.completed, icon: CheckCircle2, color: "green", description: "Successfully executed" },
    { label: "Failed", value: stats?.failed, icon: AlertCircle, color: "red", description: "Execution failures" },
  ];
  const statusData = [
  { name: "Completed", count: stats?.completed ?? 0, color: "#269568" },
  { name: "Queued", count: stats?.queued ?? 0, color: "#d99a32" },
  { name: "Running", count: stats?.running ?? 0, color: "#7862c7" },
  { name: "Failed", count: stats?.failed ?? 0, color: "#d65b50" },
  { name: "Cancelled", count: stats?.cancelled ?? 0, color: "#8995a5" },
  ];

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h1>Overview</h1>
          <p>Monitor your job queue infrastructure and execution activity.</p>
        </div>
        <button className="refresh-button" onClick={loadDashboard}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      {error && (
        <div className="error-banner">
          <AlertCircle size={17} />
          <span>{error} Check that the backend, PostgreSQL and Redis are running.</span>
        </div>
      )}

      <div className="stats-grid">
        {cards.map((card) => (
          <StatCard key={card.label} {...card} />
        ))}
      </div>
      <div className="section-heading">
  <h2>Job execution distribution</h2>
  <span className="muted-text">Live status breakdown</span>
</div>

<div className="chart-card">
  <div className="chart-header">
    <div>
      <h3>Jobs by status</h3>
      <p>Distribution of all recorded job executions</p>
    </div>
    <span className="chart-live">
      <span className="online-dot" />
      Live metrics
    </span>
  </div>

  <div className="status-chart">
    <ResponsiveContainer width="100%" height="100%">
      <BarChart
        data={statusData}
        layout="vertical"
        margin={{ top: 5, right: 30, left: 10, bottom: 5 }}
      >
        <CartesianGrid strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" allowDecimals={false} />
        <YAxis
          type="category"
          dataKey="name"
          width={85}
          tick={{ fontSize: 11, fill: "#64748b" }}
        />
        <Tooltip />
        <Bar dataKey="count" name="Jobs" radius={[0, 5, 5, 0]} barSize={22}>
          {statusData.map((entry) => (
            <Cell key={entry.name} fill={entry.color} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  </div>
</div>

      <div className="section-heading">
        <h2>Infrastructure health</h2>
        <StatusBadge status={monitoring?.status || "unavailable"} />
      </div>

      <div className="health-grid">
        <div className="health-card">
          <span>Active Workers</span>
          <strong>{monitoring?.workers?.active ?? "—"}</strong>
          <small>Registered worker heartbeats</small>
        </div>
        <div className="health-card">
          <span>High Priority Queue</span>
          <strong>{monitoring?.queues?.high ?? "—"}</strong>
          <small>Pending jobs</small>
        </div>
        <div className="health-card">
          <span>Medium Priority Queue</span>
          <strong>{monitoring?.queues?.medium ?? "—"}</strong>
          <small>Pending jobs</small>
        </div>
        <div className="health-card">
          <span>Low Priority Queue</span>
          <strong>{monitoring?.queues?.low ?? "—"}</strong>
          <small>Pending jobs</small>
        </div>
      </div>

      <div className="section-heading">
        <h2>Recent jobs</h2>
        <span className="muted-text">Latest 8 records</span>
      </div>

      <div className="table-container">
        <table>
          <thead>
            <tr>
              <th>JOB ID</th>
              <th>TASK</th>
              <th>PRIORITY</th>
              <th>STATUS</th>
              <th>RETRIES</th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((job) => (
              <tr key={job.id}>
                <td className="job-id">#{job.id}</td>
                <td>{job.task}</td>
                <td><StatusBadge status={job.priority} /></td>
                <td><StatusBadge status={job.status} /></td>
                <td>{job.retry_count}/{job.max_retries}</td>
              </tr>
            ))}
            {jobs.length === 0 && (
              <tr><td colSpan="5" className="empty-state">No jobs found.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}


export default function App() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="app-shell">
      <Sidebar open={menuOpen} close={() => setMenuOpen(false)} />
      {menuOpen && <div className="mobile-overlay" onClick={() => setMenuOpen(false)} />}
      <div className="main-area">
        <Header onMenu={() => setMenuOpen(!menuOpen)} />
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/jobs/:id" element={<JobDetails />} />
          <Route path="/jobs" element={<Jobs />} />
          <Route path="/jobs/create" element={<CreateJob />} />
          <Route path="/queues" element={<Queues />} />
          <Route path="/workers" element={<Workers />} />
          <Route path="/dlq" element={<DLQ />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </div>
    </div>
  );
}
