export function formatTimestamp(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString();
}

export default function BatchesTable({
  batches,
  checkerName,
  onCheckerNameChange,
  onInspectBatch,
  onApproveBatch,
  approvingBatchId,
}) {
  return (
    <section className="panel">
      <div className="panel-header panel-header-wrap">
        <div>
          <h2>Checker: Uploaded Batches</h2>
          <p className="muted">Inspect batch records or approve PENDING batches to AUTHORIZED.</p>
        </div>
        <div className="checker-control">
          <label htmlFor="checker-name">Checker Name:</label>
          <input
            id="checker-name"
            type="text"
            value={checkerName}
            onChange={(e) => onCheckerNameChange(e.target.value)}
            placeholder="e.g. Checker"
            maxLength={100}
          />
        </div>
      </div>

      {batches.length === 0 ? (
        <p className="empty-state">No batches uploaded yet. Upload a CSV file above to begin.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Batch</th>
                <th>Filename</th>
                <th>Maker</th>
                <th>Total Rows</th>
                <th>Valid</th>
                <th>Invalid</th>
                <th>Pending</th>
                <th>Authorized</th>
                <th>Status</th>
                <th>Uploaded At</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {batches.map((batch) => {
                const isPending = batch.status === "PENDING" && batch.pending_count > 0;
                const isApproving = approvingBatchId === batch.id;
                return (
                  <tr key={batch.id}>
                    <td>#{batch.id}</td>
                    <td className="mono">{batch.filename}</td>
                    <td>{batch.uploaded_by}</td>
                    <td>{batch.total_rows}</td>
                    <td>{batch.valid_count}</td>
                    <td>{batch.invalid_count}</td>
                    <td>{batch.pending_count}</td>
                    <td>{batch.authorized_count}</td>
                    <td>
                      <span className={`badge badge-${batch.status.toLowerCase()}`}>
                        {batch.status}
                      </span>
                    </td>
                    <td>{formatTimestamp(batch.created_at)}</td>
                    <td className="actions-cell">
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => onInspectBatch(batch.id)}
                      >
                        View
                      </button>
                      {isPending && (
                        <button
                          type="button"
                          className="btn btn-approve btn-sm"
                          disabled={isApproving}
                          onClick={() => onApproveBatch(batch.id)}
                        >
                          {isApproving ? "Approving..." : "Approve Batch"}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
