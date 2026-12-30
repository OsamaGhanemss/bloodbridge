import { useEffect, useState } from "react";
import { apiRequest } from "../api/client";

const GROUPS = ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"];

export default function ScreeningPage() {
  const [units, setUnits] = useState([]);
  const [screenedUnits, setScreenedUnits] = useState([]);
  const [selectedRecord, setSelectedRecord] = useState(null);
  const [unitId, setUnitId] = useState("");
  const [hiv, setHiv] = useState("negative");
  const [hbv, setHbv] = useState("negative");
  const [hcv, setHcv] = useState("negative");
  const [syphilis, setSyphilis] = useState("negative");
  const [confirmedGroup, setConfirmedGroup] = useState("O+");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function loadUnits() {
    try {
      const [collected, screened] = await Promise.all([
        apiRequest("/api/units?state=Collected"),
        apiRequest("/api/units?has_screening=true"),
      ]);
      setUnits(collected);
      setScreenedUnits(screened);
      if (collected.length > 0) {
        setUnitId(String(collected[0].id));
        setConfirmedGroup(collected[0].blood_group);
      } else {
        setUnitId("");
      }
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadUnits();
  }, []);

  function handleSelectUnit(id) {
    setUnitId(id);
    const match = units.find((u) => String(u.id) === id);
    if (match) setConfirmedGroup(match.blood_group);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setMessage("");
    setError("");
    try {
      const resp = await apiRequest(`/api/units/${unitId}/screening`, {
        method: "POST",
        body: JSON.stringify({
          hiv,
          hbv,
          hcv,
          syphilis,
          confirmed_group: confirmedGroup,
        }),
      });
      setMessage(
        `Screening saved for unit U-${String(resp.unit_id).padStart(6, "0")}. New state: ${resp.unit_state} (${resp.outcome}).`
      );
      setSelectedRecord(resp.screening);
      await loadUnits();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleInspect(id) {
    setError("");
    try {
      const data = await apiRequest(`/api/units/${id}/screening`);
      setSelectedRecord(data);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <section className="card">
        <h2>Screening Results (Restricted: Technician &amp; Officer)</h2>
        <p className="muted">
          All screening results and donor deferrals are encrypted at rest with Fernet. Any reactive
          result discards the unit and defers the donor for 12 months. Group mismatch holds the unit
          in Collected and alerts officers.
        </p>

        {message && (
          <div className="banner banner-success" role="status">
            {message}
          </div>
        )}
        {error && (
          <div className="banner banner-danger" role="alert">
            {error}
          </div>
        )}

        {units.length === 0 ? (
          <div className="banner banner-info">
            No units are currently awaiting screening (state: Collected).
          </div>
        ) : (
          <form onSubmit={handleSubmit}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="scr-unit">Unit (state: Collected)</label>
                <select
                  id="scr-unit"
                  value={unitId}
                  onChange={(e) => handleSelectUnit(e.target.value)}
                  required
                >
                  {units.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.label} — Donor {u.donor_reference} ({u.blood_group})
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="scr-group">Confirmed blood group</label>
                <select
                  id="scr-group"
                  value={confirmedGroup}
                  onChange={(e) => setConfirmedGroup(e.target.value)}
                >
                  {GROUPS.map((g) => (
                    <option key={g} value={g}>
                      {g}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="form-grid">
              {[
                ["scr-hiv", "HIV", hiv, setHiv],
                ["scr-hbv", "Hepatitis B", hbv, setHbv],
                ["scr-hcv", "Hepatitis C", hcv, setHcv],
                ["scr-syphilis", "Syphilis", syphilis, setSyphilis],
              ].map(([id, label, val, setter]) => (
                <div key={id} className="field">
                  <label htmlFor={id}>{label}</label>
                  <select id={id} value={val} onChange={(e) => setter(e.target.value)}>
                    <option value="negative">negative</option>
                    <option value="reactive">reactive</option>
                  </select>
                </div>
              ))}
            </div>

            <button type="submit" className="btn btn-primary">
              Save screening results
            </button>
          </form>
        )}
      </section>

      <section className="card">
        <h3>Recently Screened Units (Encrypted at Rest)</h3>
        <p className="muted" style={{ marginTop: 0 }}>
          Authorized roles (lab technician &amp; bank officer) may transparently decrypt and inspect
          recorded screening results.
        </p>

        {selectedRecord && (
          <div className="banner banner-info" role="status">
            <strong>
              Decrypted record for U-{String(selectedRecord.unit_id).padStart(6, "0")}:
            </strong>{" "}
            HIV={selectedRecord.hiv} · HBV={selectedRecord.hbv} · HCV={selectedRecord.hcv} ·
            Syphilis={selectedRecord.syphilis} · Confirmed group={selectedRecord.confirmed_group} ·
            Recorded by {selectedRecord.recorded_by_username}
          </div>
        )}

        <div className="table-wrap" tabIndex={0} role="region" aria-label="Screened units">
          <table>
            <thead>
              <tr>
                <th>Unit</th>
                <th>Donor Ref</th>
                <th>Group</th>
                <th>Unit State</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {screenedUnits.length === 0 ? (
                <tr>
                  <td colSpan="5" className="muted">
                    No screened units recorded yet.
                  </td>
                </tr>
              ) : (
                screenedUnits.slice(0, 20).map((u) => (
                  <tr key={u.id}>
                    <td className="tabular">
                      <strong>{u.label}</strong>
                    </td>
                    <td className="tabular">{u.donor_reference}</td>
                    <td>
                      <span className="badge badge-group">{u.blood_group}</span>
                    </td>
                    <td>{u.state}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleInspect(u.id)}
                      >
                        View decrypted record
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
