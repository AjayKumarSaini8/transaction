import { formatTimestamp } from "./BatchesTable";

export default function AuditLogTable({ logs }) {
  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Audit Log</h2>
          <p className="muted">Chronological record of Maker uploads and Checker approvals.</p>
        </div>
      </div>

      {logs.length === 0 ? (
        <p className="empty-state">No audit log entries recorded yet.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Action</th>
                <th>Actor</th>
                <th>Batch</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((entry) => (
                <tr key={entry.id}>
                  <td>{formatTimestamp(entry.created_at)}</td>
                  <td>
                    <span
                      className={`badge ${
                        entry.action === "BATCH_APPROVED" ? "badge-authorized" : "badge-pending"
                      }`}
                    >
                      {entry.action}
                    </span>
                  </td>
                  <td>{entry.actor}</td>
                  <td>{entry.batch_id ? `#${entry.batch_id}` : "—"}</td>
                  <td>{entry.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
