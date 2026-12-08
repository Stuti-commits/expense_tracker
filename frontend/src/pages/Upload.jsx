import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api.js";

const BANKS = [{ value: "karnataka_bank", label: "Karnataka Bank" }];

export default function Upload({ onViewTransactions }) {
  const [bank, setBank] = useState(BANKS[0].value);
  const [file, setFile] = useState(null);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [statements, setStatements] = useState([]);
  const fileInput = useRef(null);

  const loadStatements = useCallback(async () => {
    try {
      setStatements(await api.listStatements());
    } catch {
      // The history list is a nice-to-have; upload errors are shown separately.
    }
  }, []);

  useEffect(() => {
    loadStatements();
  }, [loadStatements]);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!file) {
      setError({ message: "Choose a PDF file first." });
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const data = await api.uploadStatement({ file, password, bankName: bank });
      setResult(data);
      setFile(null); // keep the file selected on failure so a retry is one click
      if (fileInput.current) fileInput.current.value = "";
    } catch (err) {
      setError(err);
    } finally {
      // Never keep the PDF password around after the request is done.
      setPassword("");
      setBusy(false);
      loadStatements();
    }
  }

  return (
    <div className="stack">
      <form className="card" onSubmit={handleSubmit}>
        <h2>Upload a statement</h2>
        <p className="muted">
          Your PDF password is sent once to decrypt the file. It is not stored.
        </p>

        <label>
          Bank
          <select value={bank} onChange={(e) => setBank(e.target.value)}>
            {BANKS.map((b) => (
              <option key={b.value} value={b.value}>
                {b.label}
              </option>
            ))}
          </select>
        </label>

        <label>
          Statement PDF
          <input
            ref={fileInput}
            type="file"
            accept="application/pdf,.pdf"
            onChange={(e) => setFile(e.target.files[0] ?? null)}
          />
        </label>

        <label>
          PDF password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            // "new-password" stops the browser filling in your login password here.
            autoComplete="new-password"
            required
          />
        </label>

        {error && (
          <div className="banner error">
            {error.message}
            {error.status === 409 && error.code === "already_uploaded" && (
              <div className="muted">Nothing was changed.</div>
            )}
          </div>
        )}

        {result && (
          <div className="banner ok">
            Done: {result.inserted_count} new transactions added
            {result.skipped_duplicate_count > 0 &&
              `, ${result.skipped_duplicate_count} duplicates skipped`}
            .{" "}
            <button type="button" className="link" onClick={onViewTransactions}>
              View transactions
            </button>
          </div>
        )}

        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Processing…" : "Upload and parse"}
        </button>
      </form>

      <div className="card">
        <h2>Upload history</h2>
        {statements.length === 0 ? (
          <p className="muted">No statements yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Uploaded</th>
                <th>Bank</th>
                <th>Status</th>
                <th className="num">Transactions</th>
                <th className="num">Attempts</th>
              </tr>
            </thead>
            <tbody>
              {statements.map((s) => (
                <tr key={s.id}>
                  <td>{new Date(s.uploaded_at).toLocaleString("en-IN")}</td>
                  <td>{s.bank_name}</td>
                  <td>
                    <span className={`badge ${s.status}`}>{s.status}</span>
                    {s.status === "failed" && (
                      <div className="muted small">
                        {s.failure_reason} Upload the same file again to retry.
                      </div>
                    )}
                  </td>
                  <td className="num">{s.transaction_count ?? "—"}</td>
                  <td className="num">{s.attempt_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
