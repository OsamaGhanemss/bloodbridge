import { useEffect, useState } from "react";
import { apiRequest } from "../api/client";

export default function AuditLogPage() {
  const [entries, setEntries] = useState([]);
  const [unitId, setUnitId] = useState("");
  const [action, setAction] = useState("");
  const [error, setError] = useState("");

  async function loadAudit(e) {
    if (e) e.preventDefault();
    setError("");
    try {
      const params = new URLSearchParams();
      if (unitId.trim()) params.set("unit_id", unitId.trim());
      if (action.trim()) params.set("action", action.trim());
      const query = params.toString() ? `?${params.toString()}` : "";
      const data = await apiRequest(`/api/audit${query}`);
      setEntries(data);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadAudit();
  }, []);

  return (
    <section className="card">
      <h2>Audit Log (Admin Only — Read-Only)</h2>
      <p className="muted">
        Entries are insert-only and written in the same transaction as each business action. No edit or delete controls exist.
      </p>

      {error && (
        <div className="banner banner-danger" role="alert">
          {error}
        </div>
      )}

      <form className="inline-actions" onSubmit={loadAudit} style={{ marginBottom: "1rem" }}>
        <input
          aria-label="Filter by unit ID"
          placeholder="Unit ID (e.g. 12)"
          value={unitId}
          onChange={(e) => setUnitId(e.target.value)}
          style={{ padding: "0.45rem 0.65rem", border: "1px solid #94a3b8", borderRadius: "6px" }}
        />
        <select
          aria-label="Filter by action"
          value={action}
          onChange={(e) => setAction(e.target.value)}
          style={{ padding: "0.45rem 0.65rem", border: "1px solid #94a3b8", borderRadius: "6px" }}
        >
          <option value="">All actions</option>
          <option value="register_donor">register_donor</option>
          <option value="donation">donation</option>
          <option value="screening">screening</option>
          <option value="create_request">create_request</option>
          <option value="reserve">reserve</option>
          <option value="issue">issue</option>
          <option value="cancel_reservation">cancel_reservation</option>
          <option value="cancel_request">cancel_request</option>
          <option value="lapse">lapse</option>
          <option value="expire">expire</option>
          <option value="discard">discard</option>
        </select>
        <button type="submit" className="btn btn-primary btn-sm">Apply filters</button>
      </form>

      <div className="table-wrap" tabIndex={0} role="region" aria-label="Audit entries">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Actor</th>
              <th>Action</th>
              <th>Target</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((entry) => (
              <tr key={entry.id}>
                <td>{new Date(entry.timestamp).toLocaleString()}</td>
                <td>{entry.actor_username}</td>
                <td><code>{entry.action}</code></td>
                <td>{entry.target_type}:{entry.target_id}</td>
                <td><code style={{ fontSize: "0.78rem" }}>{JSON.stringify(entry.details)}</code></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
