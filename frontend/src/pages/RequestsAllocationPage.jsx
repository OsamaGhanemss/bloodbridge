import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../auth/AuthContext";

const GROUPS = ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"];
const MAX_ROWS = 40;
const FILTERS = [
  { id: "all", label: "All" },
  { id: "emergency", label: "Emergency" },
  { id: "Open", label: "Open" },
  { id: "Partially reserved", label: "Partially reserved" },
  { id: "Reserved", label: "Reserved" },
  { id: "Fulfilled", label: "Fulfilled" },
  { id: "Cancelled", label: "Cancelled" },
];

export default function RequestsAllocationPage({ onNotificationsUpdated }) {
  const { user } = useAuth();
  const isOfficer = user.role === "bank_officer";

  const [requests, setRequests] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [activeFilter, setActiveFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [ward, setWard] = useState(user.ward || "Ward A");
  const [patientRef, setPatientRef] = useState("");
  const [bloodGroup, setBloodGroup] = useState("O-");
  const [unitsNeeded, setUnitsNeeded] = useState("1");
  const [urgency, setUrgency] = useState("routine");
  const [crossmatchChecks, setCrossmatchChecks] = useState({});
  const [discardReason, setDiscardReason] = useState({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadData = useCallback(
    async (filter = activeFilter, q = search) => {
      try {
        const params = new URLSearchParams();
        if (filter === "emergency") {
          params.set("urgency", "emergency");
        } else if (filter !== "all") {
          params.set("state", filter);
        }
        if (q.trim()) params.set("search", q.trim());
        params.set("limit", String(MAX_ROWS));
        const query = `?${params.toString()}`;

        const [reqs, notifs] = await Promise.all([
          apiRequest(`/api/requests${query}`),
          apiRequest("/api/notifications"),
        ]);
        setRequests(reqs);
        setNotifications(notifs);
        if (onNotificationsUpdated) {
          onNotificationsUpdated(notifs.filter((n) => !n.is_read).length);
        }
      } catch (err) {
        setError(err.message);
      }
    },
    [activeFilter, search, onNotificationsUpdated]
  );

  useEffect(() => {
    loadData();
  }, [activeFilter]);

  async function handleCreateRequest(e) {
    e.preventDefault();
    setMessage("");
    setError("");
    try {
      const created = await apiRequest("/api/requests", {
        method: "POST",
        body: JSON.stringify({
          ward,
          patient_ref: patientRef,
          blood_group: bloodGroup,
          units_needed: Number(unitsNeeded),
          urgency,
        }),
      });
      setMessage(
        `Created request ${created.label} (${created.blood_group} x${created.units_needed}, ${created.urgency}).`
      );
      setPatientRef("");
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAllocate(reqId) {
    setMessage("");
    setError("");
    try {
      const res = await apiRequest(`/api/requests/${reqId}/allocate`, { method: "POST" });
      const shortageText = res.shortage > 0 ? ` Shortage: ${res.shortage} unit(s).` : "";
      setMessage(
        `Allocated ${res.reserved_now} unit(s). Request state: ${res.request_state}.${shortageText}`
      );
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCancel(reqId) {
    setMessage("");
    setError("");
    try {
      const res = await apiRequest(`/api/requests/${reqId}/cancel`, { method: "POST" });
      setMessage(
        `Cancelled ${res.label}. Released ${res.released_units} reserved unit(s) back to stock.`
      );
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleIssue(resId) {
    setMessage("");
    setError("");
    try {
      const res = await apiRequest(`/api/reservations/${resId}/issue`, {
        method: "POST",
        body: JSON.stringify({ crossmatch_done: Boolean(crossmatchChecks[resId]) }),
      });
      setMessage(
        `Unit U-${String(res.unit_id).padStart(6, "0")} issued after crossmatch confirmation. Request state: ${res.request_state}.`
      );
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDiscardReserved(unitId) {
    setMessage("");
    setError("");
    const reason = (discardReason[unitId] || "").trim();
    try {
      const res = await apiRequest(`/api/units/${unitId}/discard`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      });
      const replText = res.replacement_unit_id
        ? ` Replacement unit U-${String(res.replacement_unit_id).padStart(6, "0")} reserved.`
        : " No compatible replacement available.";
      setMessage(`Discarded damaged unit U-${String(unitId).padStart(6, "0")}.${replText}`);
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleMarkRead(notifId) {
    try {
      await apiRequest(`/api/notifications/${notifId}/read`, { method: "POST" });
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleMarkAllRead() {
    try {
      await apiRequest("/api/notifications/read-all", { method: "POST" });
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div>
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

      <div className="grid-2">
        <section className="card">
          <h2>New Ward Request</h2>
          <p className="muted">
            Enter a patient reference number only (never a patient name). 1–6 units per request.
          </p>
          <form onSubmit={handleCreateRequest}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="req-ward">Ward</label>
                <input
                  id="req-ward"
                  value={ward}
                  onChange={(e) => setWard(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="req-patient">Patient ref. (no name)</label>
                <input
                  id="req-patient"
                  value={patientRef}
                  onChange={(e) => setPatientRef(e.target.value)}
                  placeholder="P-77310"
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="req-group">Blood group</label>
                <select
                  id="req-group"
                  value={bloodGroup}
                  onChange={(e) => setBloodGroup(e.target.value)}
                >
                  {GROUPS.map((g) => (
                    <option key={g} value={g}>
                      {g}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="req-units">Units (1–6)</label>
                <input
                  id="req-units"
                  type="number"
                  min="1"
                  max="6"
                  value={unitsNeeded}
                  onChange={(e) => setUnitsNeeded(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="req-urgency">Urgency</label>
                <select
                  id="req-urgency"
                  value={urgency}
                  onChange={(e) => setUrgency(e.target.value)}
                >
                  <option value="routine">routine</option>
                  <option value="emergency">emergency</option>
                </select>
              </div>
            </div>
            <button type="submit" className="btn btn-primary">
              Submit request
            </button>
          </form>
        </section>

        <section className="card">
          <div
            className="inline-actions"
            style={{ justifyContent: "space-between", marginBottom: "0.6rem" }}
          >
            <h2 style={{ margin: 0 }}>
              Notifications {unreadCount > 0 ? `(${unreadCount} unread)` : ""}
            </h2>
            {unreadCount > 0 && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={handleMarkAllRead}
              >
                Mark all read
              </button>
            )}
          </div>
          {notifications.length === 0 ? (
            <p className="muted">No notifications yet.</p>
          ) : (
            <ul className="notif-list">
              {notifications.slice(0, 15).map((n) => (
                <li key={n.id} className={`notif-item ${n.is_read ? "" : "unread"}`}>
                  <div>
                    <strong>{n.kind.replace(/_/g, " ")}:</strong> {n.message}
                  </div>
                  {!n.is_read && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => handleMarkRead(n.id)}
                    >
                      Mark read
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="card">
        <div
          className="inline-actions"
          style={{ justifyContent: "space-between", marginBottom: "0.5rem" }}
        >
          <h2 style={{ margin: 0 }}>Requests &amp; Allocations</h2>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => loadData()}>
            Refresh
          </button>
        </div>
        <p className="muted" style={{ marginTop: 0 }}>
          Note: BloodBridge supports, never replaces, the laboratory crossmatch. The crossmatch is
          performed outside the system.
        </p>

        <div className="filter-bar" role="group" aria-label="Filter requests">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              type="button"
              className={`filter-pill ${activeFilter === f.id ? "active" : ""}`}
              onClick={() => setActiveFilter(f.id)}
            >
              {f.label}
            </button>
          ))}
        </div>

        <form
          className="inline-actions"
          style={{ marginBottom: "0.85rem" }}
          onSubmit={(e) => {
            e.preventDefault();
            loadData(activeFilter, search);
          }}
        >
          <input
            aria-label="Search requests by patient reference or ward"
            placeholder="Search patient ref (e.g. P-10001) or ward"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{
              minWidth: "260px",
              padding: "0.42rem 0.65rem",
              border: "1px solid #94a3b8",
              borderRadius: "6px",
            }}
          />
          <button type="submit" className="btn btn-primary btn-sm">
            Search
          </button>
        </form>

        {requests.length === MAX_ROWS && (
          <p className="muted" role="note">
            Showing the newest {MAX_ROWS} matching requests. Use a filter or the search to find
            older ones.
          </p>
        )}

        <div className="table-wrap" tabIndex={0} role="region" aria-label="Requests">
          <table>
            <thead>
              <tr>
                <th>Request</th>
                <th>Patient Ref</th>
                <th>Group</th>
                <th>Units</th>
                <th>Urgency</th>
                <th>State</th>
                <th>Actions &amp; Reservations</th>
              </tr>
            </thead>
            <tbody>
              {requests.map((req) => (
                <tr
                  key={req.id}
                  className={
                    req.urgency === "emergency" && req.state === "Open" ? "row-alert" : ""
                  }
                >
                  <td>
                    <strong className="tabular">{req.label}</strong>
                    <div className="muted">{req.ward}</div>
                  </td>
                  <td className="tabular">{req.patient_ref}</td>
                  <td>
                    <span
                      className={`badge badge-group ${
                        req.blood_group.endsWith("-") ? "badge-group-neg" : ""
                      }`}
                    >
                      {req.blood_group}
                    </span>
                  </td>
                  <td className="tabular">{req.units_needed}</td>
                  <td>
                    {req.urgency === "emergency" ? (
                      <span className="badge badge-emergency">EMERGENCY</span>
                    ) : (
                      <span className="badge badge-muted">routine</span>
                    )}
                  </td>
                  <td>
                    <span
                      className={`badge ${
                        req.state === "Cancelled"
                          ? "badge-muted"
                          : req.state === "Partially reserved"
                          ? "badge-warn"
                          : "badge-ok"
                      }`}
                    >
                      {req.state}
                    </span>
                  </td>
                  <td>
                    <div className="inline-actions">
                      {isOfficer &&
                        (req.state === "Open" || req.state === "Partially reserved") && (
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() => handleAllocate(req.id)}
                          >
                            Allocate
                          </button>
                        )}
                      {req.state !== "Cancelled" && req.state !== "Fulfilled" && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleCancel(req.id)}
                        >
                          Cancel
                        </button>
                      )}
                    </div>

                    {req.reservations &&
                      req.reservations.map((res) => (
                        <div key={res.id} className="crossmatch-row">
                          <span className="tabular">
                            <strong>{res.unit_label}</strong> ({res.unit_blood_group}) — {res.status}
                          </span>
                          {isOfficer && res.status === "ACTIVE" && (
                            <>
                              <label
                                style={{
                                  display: "inline-flex",
                                  alignItems: "center",
                                  gap: "0.25rem",
                                }}
                              >
                                <input
                                  type="checkbox"
                                  checked={Boolean(crossmatchChecks[res.id])}
                                  onChange={(e) =>
                                    setCrossmatchChecks((prev) => ({
                                      ...prev,
                                      [res.id]: e.target.checked,
                                    }))
                                  }
                                />
                                Crossmatch done (external)
                              </label>
                              <button
                                type="button"
                                className="btn btn-primary btn-sm"
                                onClick={() => handleIssue(res.id)}
                              >
                                Issue
                              </button>
                              <input
                                aria-label={`Damage reason for ${res.unit_label}`}
                                placeholder="Damage reason"
                                value={discardReason[res.unit_id] || ""}
                                onChange={(e) =>
                                  setDiscardReason((prev) => ({
                                    ...prev,
                                    [res.unit_id]: e.target.value,
                                  }))
                                }
                                style={{ width: "120px", padding: "0.2rem 0.4rem" }}
                              />
                              <button
                                type="button"
                                className="btn btn-danger btn-sm"
                                onClick={() => handleDiscardReserved(res.unit_id)}
                              >
                                Discard/Replace
                              </button>
                            </>
                          )}
                        </div>
                      ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
