
export default function StatCard({ label, value, icon: Icon, color, description }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span>{label}</span>
        <div className={`stat-icon ${color}`}>
          <Icon size={19} />
        </div>
      </div>
      <div className="stat-value">{value ?? "—"}</div>
      <div className="stat-description">{description}</div>
    </div>
  );
}
