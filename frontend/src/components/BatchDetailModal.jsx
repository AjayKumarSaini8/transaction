import { formatTimestamp } from "./BatchesTable";

export default function BatchDetailModal({
  batch,
  isLoading,
  onClose,
  onApproveBatch,
  isApproving,
}) {
  if (!batch && !isLoading) return null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <h2>{batch ? `Batch #${batch.id} — ${batch.filename}` : "Loading batch..."}</h2>
            {batch && (
              <p className="muted">
                Maker: {batch.uploaded_by} | Created: {formatTimestamp(batch.created_at)}
                {batch.approved_at &&
                  ` | Approved by ${batch.approved_by || "Checker"} at ${formatTimestamp(
                    batch.approved_at
                  )}`}
              </p>
            )}
          </div>
          <button type="button" className="btn btn-secondary btn-sm" onClick={onClose}>
            Close
          </button>
        </div>

        {isLoading ? (
          <p className="empty-state">Loading transactions...</p>
        ) : (
          <>
            <div className="detail-meta">
              <span className={`badge badge-${batch.status.toLowerCase()}`}>{batch.status}</span>
              <span>Valid: {batch.valid_count}</span>
              <span>Invalid: {batch.invalid_count}</span>
              <span>Pending: {batch.pending_count}</span>
              <span>Authorized: {batch.authorized_count}</span>
            </div>

            <div className="table-wrap modal-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Transaction ID</th>
                    <th>Customer Name</th>
                    <th>Account Number</th>
                    <th>Amount</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {batch.transactions.map((tx) => (
                    <tr key={tx.id}>
                      <td className="mono">{tx.transaction_id}</td>
                      <td>{tx.customer_name}</td>
                      <td className="mono">{tx.account_number}</td>
                      <td>{Number(tx.amount).toFixed(2)}</td>
                      <td>
                        <span className={`badge badge-${tx.status.toLowerCase()}`}>
                          {tx.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {batch.status === "PENDING" && batch.pending_count > 0 && (
              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-approve"
                  disabled={isApproving}
                  onClick={() => onApproveBatch(batch.id)}
                >
                  {isApproving ? "Approving..." : "Approve Batch"}
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
