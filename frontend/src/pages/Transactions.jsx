import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api.js";
import {
  CATEGORIES,
  categoryLabel,
  formatDate,
  formatMoney,
  merchantLabel,
  toCents,
} from "../constants.js";

export default function Transactions() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [savingId, setSavingId] = useState(null);
  const [applyToAll, setApplyToAll] = useState(true);
  const [direction, setDirection] = useState("all");
  const [search, setSearch] = useState("");

  const load = useCallback(async () => {
    try {
      setRows(await api.listTransactions());
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function changeCategory(tx, category) {
    if (category === tx.category) return;
    setSavingId(tx.id);
    setError("");
    try {
      await api.classifyTransaction(tx.id, category, applyToAll);
      await load(); // other rows from the same merchant may have changed too
    } catch (e) {
      setError(e.message);
    } finally {
      setSavingId(null);
    }
  }

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    return rows.filter(
      (tx) =>
        (direction === "all" || tx.direction === direction) &&
        (q === "" || tx.merchant_normalized.toLowerCase().includes(q)),
    );
  }, [rows, direction, search]);

  const totals = useMemo(() => {
    let spent = 0;
    let received = 0;
    for (const tx of visible) {
      if (tx.direction === "debit") spent += toCents(tx.amount);
      else received += toCents(tx.amount);
    }
    return { spent, received };
  }, [visible]);

  if (loading) return <p className="muted">Loading transactions…</p>;

  return (
    <div className="stack">
      <div className="card">
        <div className="toolbar">
          <input
            type="search"
            placeholder="Search merchant…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select value={direction} onChange={(e) => setDirection(e.target.value)}>
            <option value="all">All</option>
            <option value="debit">Spent (debit)</option>
            <option value="credit">Received (credit)</option>
          </select>
          <label className="inline">
            <input
              type="checkbox"
              checked={applyToAll}
              onChange={(e) => setApplyToAll(e.target.checked)}
            />
            Apply category changes to all past transactions from the same merchant
          </label>
        </div>

        <div className="totals">
          <div>
            <span className="muted">Spent</span>
            <strong className="debit">{formatMoney(totals.spent)}</strong>
          </div>
          <div>
            <span className="muted">Received</span>
            <strong className="credit">{formatMoney(totals.received)}</strong>
          </div>
          <div>
            <span className="muted">Shown</span>
            <strong>{visible.length}</strong>
          </div>
        </div>
      </div>

      {error && <div className="banner error">{error}</div>}

      <div className="card table-wrap">
        {visible.length === 0 ? (
          <p className="muted">No transactions to show. Upload a statement first.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Merchant</th>
                <th className="num">Amount</th>
                <th>Category</th>
                <th>Tier</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((tx) => (
                <tr key={tx.id}>
                  <td>{formatDate(tx.date)}</td>
                  <td className="merchant" title={tx.merchant_normalized}>
                    {merchantLabel(tx.merchant_normalized)}
                  </td>
                  <td className={`num ${tx.direction}`}>
                    {tx.direction === "debit" ? "−" : "+"}
                    {formatMoney(toCents(tx.amount))}
                  </td>
                  <td>
                    <select
                      value={tx.category}
                      disabled={savingId === tx.id}
                      onChange={(e) => changeCategory(tx, e.target.value)}
                    >
                      {CATEGORIES.map((c) => (
                        <option key={c} value={c}>
                          {categoryLabel(c)}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    {tx.tier === "not_applicable" ? (
                      "—"
                    ) : (
                      <span className={`badge ${tx.tier}`}>{tx.tier}</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
