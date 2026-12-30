import { useEffect, useState } from "react";
import { apiRequest } from "../api/client";

const GROUPS = ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"];

export default function DonorDonationPage() {
  const [donors, setDonors] = useState([]);
  const [search, setSearch] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const [reference, setReference] = useState("");
  const [name, setName] = useState("");
  const [bloodGroup, setBloodGroup] = useState("O+");
  const [birthDate, setBirthDate] = useState("1995-05-15");
  const [weightKg, setWeightKg] = useState("70");

  const [selectedDonorId, setSelectedDonorId] = useState("");

  async function loadDonors(q = "") {
    try {
      const qs = q ? `?search=${encodeURIComponent(q)}` : "";
      const data = await apiRequest(`/api/donors${qs}`);
      setDonors(data);
      if (data.length > 0 && !selectedDonorId) {
        setSelectedDonorId(String(data[0].id));
      }
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadDonors();
  }, []);

  async function handleRegister(e) {
    e.preventDefault();
    setMessage("");
    setError("");
    try {
      const created = await apiRequest("/api/donors", {
        method: "POST",
        body: JSON.stringify({
          reference,
          name,
          blood_group: bloodGroup,
          birth_date: birthDate,
          weight_kg: weightKg,
        }),
      });
      setMessage(`Registered donor ${created.reference} (${created.blood_group}).`);
      setReference("");
      setName("");
      setDonors((prev) => [created, ...prev.filter((d) => d.id !== created.id)]);
      setSelectedDonorId(String(created.id));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDonation(e) {
    e.preventDefault();
    setMessage("");
    setError("");
    try {
      const unit = await apiRequest(`/api/donors/${selectedDonorId}/donations`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      setMessage(
        `Donation recorded as unit ${unit.label} (${unit.blood_group}), state: ${unit.state}, expires ${new Date(unit.expires_at).toLocaleDateString()}.`
      );
      await loadDonors(search);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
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

      <div className="grid-2">
        <section className="card">
          <h2>Register Donor</h2>
          <p className="muted">Rules checked server-side: age 18–65, weight ≥ 50 kg, unique reference.</p>
          <form onSubmit={handleRegister}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="donor-ref">Donor reference</label>
                <input
                  id="donor-ref"
                  value={reference}
                  onChange={(e) => setReference(e.target.value)}
                  placeholder="D-002001"
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="donor-name">Name</label>
                <input
                  id="donor-name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Invented Donor Name"
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="donor-group">Blood group</label>
                <select
                  id="donor-group"
                  value={bloodGroup}
                  onChange={(e) => setBloodGroup(e.target.value)}
                >
                  {GROUPS.map((g) => (
                    <option key={g} value={g}>{g}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="donor-birth">Birth date</label>
                <input
                  id="donor-birth"
                  type="date"
                  value={birthDate}
                  onChange={(e) => setBirthDate(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="donor-weight">Weight (kg)</label>
                <input
                  id="donor-weight"
                  type="number"
                  step="0.1"
                  value={weightKg}
                  onChange={(e) => setWeightKg(e.target.value)}
                  required
                />
              </div>
            </div>
            <button type="submit" className="btn btn-primary">Register donor</button>
          </form>
        </section>

        <section className="card">
          <h2>Record Donation</h2>
          <p className="muted">Rules checked server-side: ≥ 56 days since last donation, not deferred, expires in 42 days.</p>
          <form onSubmit={handleDonation}>
            <div className="field" style={{ marginBottom: "0.85rem" }}>
              <label htmlFor="select-donor">Select donor</label>
              <select
                id="select-donor"
                value={selectedDonorId}
                onChange={(e) => setSelectedDonorId(e.target.value)}
                required
              >
                {donors.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.reference} — {d.name} ({d.blood_group})
                    {d.deferred_until ? ` [Deferred until ${d.deferred_until}]` : ""}
                  </option>
                ))}
              </select>
            </div>
            <button type="submit" className="btn btn-primary" disabled={!selectedDonorId}>
              Record donation
            </button>
          </form>
        </section>
      </div>

      <section className="card">
        <div className="inline-actions" style={{ justifyContent: "space-between", marginBottom: "0.75rem" }}>
          <h3 style={{ margin: 0 }}>Donors (restricted view)</h3>
          <form
            className="inline-actions"
            onSubmit={(e) => {
              e.preventDefault();
              loadDonors(search);
            }}
          >
            <input
              aria-label="Search donors"
              placeholder="Search reference or name"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{ padding: "0.4rem 0.6rem", border: "1px solid #94a3b8", borderRadius: "6px" }}
            />
            <button type="submit" className="btn btn-secondary btn-sm">Search</button>
          </form>
        </div>

        <div className="table-wrap" tabIndex={0} role="region" aria-label="Donors">
          <table>
            <thead>
              <tr>
                <th>Reference</th>
                <th>Name</th>
                <th>Group</th>
                <th>Weight (kg)</th>
                <th>Last donation</th>
                <th>Deferred until</th>
              </tr>
            </thead>
            <tbody>
              {donors.slice(0, 25).map((d) => (
                <tr key={d.id}>
                  <td>{d.reference}</td>
                  <td>{d.name}</td>
                  <td><span className="badge badge-group">{d.blood_group}</span></td>
                  <td>{d.weight_kg}</td>
                  <td>{d.last_donation || "—"}</td>
                  <td>
                    {d.deferred_until ? (
                      <span className="badge badge-warn">{d.deferred_until}</span>
                    ) : (
                      "—"
                    )}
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
