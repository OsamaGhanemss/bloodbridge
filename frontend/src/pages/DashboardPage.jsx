import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";

export default function DashboardPage({ onNotificationsUpdated }) {
  const [data, setData] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [liveEnabled, setLiveEnabled] = useState(true);
  const [compat, setCompat] = useState(null);
  const [showCompat, setShowCompat] = useState(false);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    try {
      const [stock, notifs] = await Promise.all([
        apiRequest("/api/dashboard/stock"),
        apiRequest("/api/notifications"),
      ]);
      setData(stock);
      setAlerts(
        notifs.filter(
          (n) => !n.is_read && (n.kind === "emergency_request" || n.kind === "group_discrepancy")
        )
      );
      if (onNotificationsUpdated) {
        onNotificationsUpdated(notifs.filter((n) => !n.is_read).length);
      }
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }, [onNotificationsUpdated]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  // FR-05 acceptance criterion: emergency alerts appear on dashboard refresh within 5 s
  useEffect(() => {
    if (!liveEnabled) return undefined;
    const timer = setInterval(loadDashboard, 5000);
    return () => clearInterval(timer);
  }, [liveEnabled, loadDashboard]);

  useEffect(() => {
    if (!showCompat) return undefined;
    const onKey = (e) => e.key === "Escape" && setShowCompat(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [showCompat]);

  async function openCompatModal() {
    setShowCompat(true);
    if (!compat) {
      try {
        const res = await apiRequest("/api/compatibility");
        setCompat(res);
      } catch (err) {
        setError(err.message);
      }
    }
  }

  const totals = data
    ? data.groups.reduce(
        (acc, g) => ({
          available: acc.available + g.available,
          reserved: acc.reserved + g.reserved,
          expiring: acc.expiring + g.expiring_soon,
          belowMin: acc.belowMin + (g.below_minimum ? 1 : 0),
        }),
        { available: 0, reserved: 0, expiring: 0, belowMin: 0 }
      )
    : null;

  return (
    <div>
      <div className="print-only">
        <h2 style={{ margin: 0 }}>BloodBridge — Paper Fallback Stock Sheet (PMP 10.4)</h2>
        {data && (
          <p style={{ margin: "0.25rem 0 0" }}>
            Printed snapshot: {new Date(data.as_of).toLocaleString()} · Re-key manual allocations
            after recovery and flag as &ldquo;entered late&rdquo;.
          </p>
        )}
      </div>

      {error && (
        <div className="banner banner-danger" role="alert">
          {error}
        </div>
      )}

      {data && data.heartbeat && data.heartbeat.stale && (
        <div className="banner banner-warn" role="alert">
          <strong>Scheduler alert:</strong> Lapse/expiry job heartbeat is stale or missing. Verify
          the scheduler container.
        </div>
      )}

      {alerts.length > 0 && (
        <div className="banner banner-danger" role="alert">
          <strong>Active emergency / discrepancy alerts ({alerts.length}):</strong>{" "}
          {alerts[0].message}
        </div>
      )}

      {totals && (
        <section className="kpi-grid" aria-label="Stock summary metrics">
          <div className="kpi-card">
            <span className="kpi-label">Total Available</span>
            <span className="kpi-value">{totals.available}</span>
            <span className="kpi-sub">Ready for compatible allocation</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-label">Active Reservations</span>
            <span className="kpi-value">{totals.reserved}</span>
            <span className="kpi-sub">24-hour hold awaiting crossmatch</span>
          </div>
          <div className={`kpi-card ${totals.expiring > 0 ? "kpi-warn" : ""}`}>
            <span className="kpi-label">Expiring &lt; {data.soon_expiring_days} Days</span>
            <span className="kpi-value">{totals.expiring}</span>
            <span className="kpi-sub">Prioritized first (FEFO rule)</span>
          </div>
          <div className={`kpi-card ${totals.belowMin > 0 ? "kpi-alert" : ""}`}>
            <span className="kpi-label">Groups Below Min</span>
            <span className="kpi-value">{totals.belowMin} / 8</span>
            <span className="kpi-sub">
              {totals.belowMin > 0 ? "Immediate donor outreach needed" : "All groups healthy"}
            </span>
          </div>
        </section>
      )}

      <section className="card">
        <div
          className="inline-actions"
          style={{ justifyContent: "space-between", marginBottom: "0.85rem" }}
        >
          <div>
            <h2 style={{ marginBottom: "0.15rem" }}>Inventory Dashboard</h2>
            {data && (
              <span className="muted">
                As of {new Date(data.as_of).toLocaleString()} · Window: {data.soon_expiring_days}{" "}
                days · Last job run:{" "}
                {data.heartbeat.last_run_at
                  ? new Date(data.heartbeat.last_run_at).toLocaleString()
                  : "never"}
              </span>
            )}
          </div>
          <div className="inline-actions no-print">
            <span className={`live-pill ${liveEnabled ? "" : "paused"}`}>
              <span className="live-dot" aria-hidden="true" />
              {liveEnabled ? "Live · 5s" : "Paused"}
            </span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setLiveEnabled((prev) => !prev)}
            >
              {liveEnabled ? "Pause" : "Resume"}
            </button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={loadDashboard}>
              Refresh
            </button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={openCompatModal}>
              Compatibility Table
            </button>
            <button type="button" className="btn btn-primary btn-sm" onClick={() => window.print()}>
              Print Fallback Sheet
            </button>
          </div>
        </div>

        {data && (
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Stock per blood group">
            <table>
              <thead>
                <tr>
                  <th>Group</th>
                  <th>Avail.</th>
                  <th>Stock vs Minimum</th>
                  <th>Reserved</th>
                  <th>&lt; {data.soon_expiring_days} days</th>
                  <th>Min.</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {data.groups.map((row) => {
                  const rawPct =
                    row.minimum > 0 ? Math.round((row.available / row.minimum) * 100) : 100;
                  const barWidth = Math.min(100, rawPct);
                  const barClass = row.below_minimum ? "danger" : rawPct < 130 ? "warn" : "";
                  const isNeg = row.blood_group.endsWith("-");
                  return (
                    <tr key={row.blood_group} className={row.below_minimum ? "row-alert" : ""}>
                      <td>
                        <span className={`badge badge-group ${isNeg ? "badge-group-neg" : ""}`}>
                          {row.blood_group}
                        </span>
                      </td>
                      <td className="tabular">
                        <strong>{row.available}</strong>
                      </td>
                      <td>
                        <div className="stock-bar-wrap">
                          <div className="stock-bar" aria-hidden="true">
                            <div
                              className={`stock-bar-fill ${barClass}`}
                              style={{ width: `${barWidth}%` }}
                            />
                          </div>
                          <span className="muted tabular" style={{ minWidth: "44px" }}>
                            {rawPct}%
                          </span>
                        </div>
                      </td>
                      <td className="tabular">{row.reserved}</td>
                      <td className="tabular">{row.expiring_soon}</td>
                      <td className="tabular">{row.minimum}</td>
                      <td>
                        {row.below_minimum ? (
                          <span className="badge badge-emergency">Below minimum</span>
                        ) : (
                          <span className="badge badge-ok">OK</span>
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

      {showCompat && (
        <div
          className="modal-backdrop no-print"
          role="dialog"
          aria-modal="true"
          aria-labelledby="compat-modal-title"
          onClick={() => setShowCompat(false)}
        >
          <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
            <div
              className="inline-actions"
              style={{ justifyContent: "space-between", marginBottom: "0.75rem" }}
            >
              <h2 id="compat-modal-title" style={{ margin: 0 }}>
                Red-Cell Compatibility Table (PMP 5.6)
              </h2>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                autoFocus
                onClick={() => setShowCompat(false)}
              >
                Close
              </button>
            </div>
            {compat ? (
              <>
                <p className="muted" style={{ marginTop: 0 }}>
                  Rows = Donor group · Columns = Patient group · Table hash:{" "}
                  <code>#{compat.hash}</code>
                  <br />
                  {compat.rule}
                </p>
                <div className="table-wrap" tabIndex={0} role="region" aria-label="Compatibility table">
                  <table>
                    <thead>
                      <tr>
                        <th>Donor \ Patient</th>
                        {compat.blood_groups.map((pg) => (
                          <th key={pg} style={{ textAlign: "center" }}>
                            {pg}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {compat.blood_groups.map((dg) => (
                        <tr key={dg}>
                          <td>
                            <strong>{dg}</strong>
                          </td>
                          {compat.blood_groups.map((pg) => {
                            const ok = compat.table[dg].includes(pg);
                            return (
                              <td
                                key={pg}
                                className={`compat-cell ${ok ? "compat-yes" : "compat-no"}`}
                              >
                                {ok ? "✓" : "–"}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <p className="muted">Loading compatibility matrix…</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
