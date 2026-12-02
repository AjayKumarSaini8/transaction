export default function DashboardStats({ batches }) {
  const totalBatches = batches.length;
  const pendingBatches = batches.filter((b) => b.status === "PENDING").length;
  const authorizedBatches = batches.filter((b) => b.status === "AUTHORIZED").length;
  const pendingTransactions = batches.reduce((sum, b) => sum + (b.pending_count || 0), 0);
  const authorizedTransactions = batches.reduce(
    (sum, b) => sum + (b.authorized_count || 0),
    0
  );

  const cards = [
    { label: "Total Batches", value: totalBatches, tone: "neutral" },
    { label: "Pending Batches", value: pendingBatches, tone: "warning" },
    { label: "Authorized Batches", value: authorizedBatches, tone: "success" },
    { label: "Pending Transactions", value: pendingTransactions, tone: "warning" },
    { label: "Authorized Transactions", value: authorizedTransactions, tone: "success" },
  ];

  return (
    <section className="stats-grid" aria-label="Operations summary">
      {cards.map((card) => (
        <div key={card.label} className={`stat-card stat-${card.tone}`}>
          <span className="stat-label">{card.label}</span>
          <strong className="stat-value">{card.value}</strong>
        </div>
      ))}
    </section>
  );
}
