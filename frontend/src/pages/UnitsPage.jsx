import { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../auth/AuthContext";

const MAX_ROWS = 100;
const STATES = ["", "Collected", "Available", "Reserved", "Issued", "Discarded", "Expired"];
const GROUPS = ["", "O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"];

function formatExpiryCountdown(expiresAt, state) {
  if (state === "Expired") return "Expired";
  if (state === "Discarded") return "Discarded";
  if (state === "Issued") return "Issued";
  const diffMs = new Date(expiresAt).getTime() - Date.now();
  const diffHours = Math.round(diffMs / (1000 * 60 * 60));
  if (diffHours <= 0) return "Past expiry";
  if (diffHours < 24) return `${diffHours}h left (<24h excl.)`;
  const days = Math.floor(diffHours / 24);
  const remHours = diffHours % 24;
  return `${days}d ${remHours}h left`;
}

function stateBadgeClass(state) {
  if (state === "Available") return "badge-ok";
  if (state === "Reserved" || state === "Collected") return "badge-warn";
  if (state === "Discarded" || state === "Expired") return "badge-emergency";
  return "badge-muted";
}

export default function UnitsPage() {
  const { user } = useAuth();
  const isOfficer = user.role === "bank_officer";

  const [units, setUnits] = useState([]);
  const [stateFilter, setStateFilter] = useState("Available");
  const [groupFilter, setGroupFilter] = useState("");
  const [search, setSearch] = useState("");
  const [reasons, setReasons] = useState({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function loadUnits(st = stateFilter, bg = groupFilter, q = search) {
    try {
      const params = new URLSearchParams();
      if (st) params.set("state", st);
      if (bg) params.set("blood_group", bg);
      if (q.trim()) params.set("search", q.trim());
      params.set("limit", String(MAX_ROWS));
      const query = `?${params.toString()}`;
      const data = await apiRequest(`/api/units${query}`);
      setUnits(data);
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadUnits();
  }, [stateFilter, groupFilter]);

  async function handleDiscard(unit) {
    setMessage("");
    setError("");
    const reason = (reasons[unit.id] || "").trim();
    try {
      const res = await apiRequest(`/api/units/${unit.id}/discard`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      });
      const replNote =
        unit.state === "Reserved"
          ? res.replacement_unit_id
            ? ` Replacement U-${String(res.replacement_unit_id).padStart(6, "0")} reserved.`
            : " No compatible replacement available (shortage)."
          : "";
      setMessage(`Discarded unit ${unit.label} (${unit.blood_group}).${replNote}`);
      setReasons((prev) => ({ ...prev, [unit.id]: "" }));
      await loadUnits();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="card">
      <div
        className="inline-actions"
        style={{ justifyContent: "space-between", marginBottom: "0.5rem" }}
      >
        <div>
          <h2 style={{ marginBottom: "0.15rem" }}>Units Inventory</h2>
          <p className="muted" style={{ margin: 0 }}>
            No donor health data is returned on this view.{" "}
            {isOfficer
              ? "Officers may discard damaged Available (FR-13) or Reserved (FR-17) units with a mandatory reason."
              : "Read-only inventory view for lab technicians."}
          </p>
        </div>
        <button type="button" className="btn btn-secondary btn-sm" onClick={() => loadUnits()}>
          Refresh
        </button>
      </div>

      {message && (
        <div className="banner banner-success banner-sticky" role="status">
          {message}
        </div>
      )}
      {error && (
        <div className="banner banner-danger banner-sticky" role="alert">
          {error}
        </div>
      )}

      <div className="filter-bar" role="group" aria-label="Filter units by state">
        {STATES.map((st) => (
          <button
            key={st || "all"}
            type="button"
            className={`filter-pill ${stateFilter === st ? "active" : ""}`}
            onClick={() => setStateFilter(st)}
          >
            {st || "All states"}
          </button>
        ))}
      </div>

      <form
        className="inline-actions"
        style={{ marginBottom: "0.9rem" }}
        onSubmit={(e) => {
          e.preventDefault();
          loadUnits(stateFilter, groupFilter, search);
        }}
      >
        <select
          aria-label="Filter by blood group"
          value={groupFilter}
          onChange={(e) => setGroupFilter(e.target.value)}
          style={{ padding: "0.42rem 0.65rem", border: "1px solid #94a3b8", borderRadius: "6px" }}
        >
          {GROUPS.map((g) => (
            <option key={g || "all"} value={g}>
              {g || "All blood groups"}
            </option>
          ))}
        </select>
        <input
          aria-label="Search unit ID or donor reference"
          placeholder="Search unit ID (e.g. U-000012) or donor ref"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{
            minWidth: "240px",
            padding: "0.42rem 0.65rem",
            border: "1px solid #94a3b8",
            borderRadius: "6px",
          }}
        />
        <button type="submit" className="btn btn-primary btn-sm">
          Search
        </button>
      </form>

      {units.length === MAX_ROWS && (
        <p className="muted" role="note">
          Showing the {MAX_ROWS} matching units that expire first. Use the filters or the search to
          find others.
        </p>
      )}

      <div className="table-wrap" tabIndex={0} role="region" aria-label="Units">
        <table>
          <thead>
            <tr>
              <th>Unit</th>
              <th>Donor Ref</th>
              <th>Group</th>
              <th>State</th>
              <th>Expires</th>
              <th>Countdown</th>
              <th>Notes / Actions</th>
            </tr>
          </thead>
          <tbody>
            {units.length === 0 ? (
              <tr>
                <td colSpan="7" className="muted">
                  No units match the selected filters.
                </td>
              </tr>
            ) : (
              units.map((unit) => {
                const canDiscard =
                  isOfficer && (unit.state === "Available" || unit.state === "Reserved");
                const isNeg = unit.blood_group.endsWith("-");
                return (
                  <tr key={unit.id}>
                    <td className="tabular">
                      <strong>{unit.label}</strong>
                    </td>
                    <td className="tabular">{unit.donor_reference}</td>
                    <td>
                      <span className={`badge badge-group ${isNeg ? "badge-group-neg" : ""}`}>
                        {unit.blood_group}
                      </span>
                    </td>
                    <td>
                      <span className={`badge ${stateBadgeClass(unit.state)}`}>{unit.state}</span>
                    </td>
                    <td className="tabular">{new Date(unit.expires_at).toLocaleDateString()}</td>
                    <td className="tabular muted">
                      {formatExpiryCountdown(unit.expires_at, unit.state)}
                    </td>
                    <td>
                      {canDiscard ? (
                        <div className="inline-actions">
                          <input
                            aria-label={`Discard reason for ${unit.label}`}
                            placeholder="Reason (required)"
                            value={reasons[unit.id] || ""}
                            onChange={(e) =>
                              setReasons((prev) => ({ ...prev, [unit.id]: e.target.value }))
                            }
                            style={{
                              width: "145px",
                              padding: "0.28rem 0.45rem",
                              border: "1px solid #94a3b8",
                              borderRadius: "6px",
                              fontSize: "0.82rem",
                            }}
                          />
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            onClick={() => handleDiscard(unit)}
                          >
                            {unit.state === "Reserved" ? "Discard & Replace" : "Discard"}
                          </button>
                        </div>
                      ) : unit.discard_reason ? (
                        <span className="muted">{unit.discard_reason}</span>
                      ) : (
                        <span className="muted">{unit.has_screening ? "Screened" : "—"}</span>
                      )}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
