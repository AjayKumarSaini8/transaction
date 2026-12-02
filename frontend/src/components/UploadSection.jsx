import { useRef, useState } from "react";
import { uploadCsv } from "../api/client";

export default function UploadSection({ onUploadSuccess }) {
  const fileInputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [makerName, setMakerName] = useState("Maker");
  const [isUploading, setIsUploading] = useState(false);
  const [result, setResult] = useState(null);
  const [errorBanner, setErrorBanner] = useState("");
  const [invalidRows, setInvalidRows] = useState([]);

  async function handleSubmit(event) {
    event.preventDefault();
    if (!selectedFile) {
      setErrorBanner("Please select a .csv file to upload.");
      return;
    }

    setIsUploading(true);
    setErrorBanner("");
    setResult(null);
    setInvalidRows([]);

    try {
      const response = await uploadCsv(selectedFile, makerName.trim() || "Maker");
      setResult(response);
      setInvalidRows(response.invalid_rows || []);
      setSelectedFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      onUploadSuccess?.();
    } catch (err) {
      setErrorBanner(err.message || "Failed to upload CSV file.");
      if (err.payload && Array.isArray(err.payload.invalid_rows)) {
        setInvalidRows(err.payload.invalid_rows);
      }
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Maker: Upload Transaction CSV</h2>
          <p className="muted">
            Expected columns: <code>transaction_id, customer_name, account_number, amount</code>
          </p>
        </div>
      </div>

      <form className="upload-form" onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="maker-name">Maker Name</label>
          <input
            id="maker-name"
            type="text"
            value={makerName}
            onChange={(e) => setMakerName(e.target.value)}
            placeholder="e.g. Maker"
            maxLength={100}
          />
        </div>

        <div className="form-group file-group">
          <label htmlFor="csv-file">CSV File</label>
          <input
            id="csv-file"
            ref={fileInputRef}
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
          />
        </div>

        <div className="form-actions">
          <button type="submit" className="btn btn-primary" disabled={isUploading}>
            {isUploading ? "Validating & Uploading..." : "Upload CSV"}
          </button>
        </div>
      </form>

      {errorBanner && <div className="alert alert-error">{errorBanner}</div>}

      {result && (
        <div className="alert alert-success">
          <strong>{result.message}</strong>
          <span className="alert-meta">
            Total: {result.total_rows} | Valid (PENDING): {result.valid_count} | Invalid:{" "}
            {result.invalid_count}
          </span>
        </div>
      )}

      {invalidRows.length > 0 && (
        <div className="invalid-rows-box">
          <h3>Rejected Rows ({invalidRows.length})</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>CSV Row</th>
                  <th>Transaction ID</th>
                  <th>Customer</th>
                  <th>Amount</th>
                  <th>Error Reason</th>
                </tr>
              </thead>
              <tbody>
                {invalidRows.map((row, idx) => (
                  <tr key={`${row.row_number}-${idx}`}>
                    <td>#{row.row_number}</td>
                    <td>{row.transaction_id || "—"}</td>
                    <td>{row.customer_name || "—"}</td>
                    <td>{row.amount || "—"}</td>
                    <td className="error-reason">{row.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
