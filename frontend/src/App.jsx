import { useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import Login from "./pages/Login.jsx";
import Upload from "./pages/Upload.jsx";
import Transactions from "./pages/Transactions.jsx";

export default function App() {
  const { user, ready, syncError, logout } = useAuth();
  const [tab, setTab] = useState("upload");

  if (!ready) return <p className="center muted">Loading…</p>;
  if (!user) return <Login />;

  return (
    <div className="app">
      <header className="topbar">
        <h1>Expense Tracker</h1>
        <nav>
          <button
            className={tab === "upload" ? "tab active" : "tab"}
            onClick={() => setTab("upload")}
          >
            Upload
          </button>
          <button
            className={tab === "transactions" ? "tab active" : "tab"}
            onClick={() => setTab("transactions")}
          >
            Transactions
          </button>
        </nav>
        <div className="user">
          <span className="muted">{user.email}</span>
          <button className="link" onClick={logout}>
            Sign out
          </button>
        </div>
      </header>

      {syncError && <div className="banner error">Backend problem: {syncError}</div>}

      <main>
        {tab === "upload" ? (
          <Upload onViewTransactions={() => setTab("transactions")} />
        ) : (
          <Transactions />
        )}
      </main>
    </div>
  );
}
