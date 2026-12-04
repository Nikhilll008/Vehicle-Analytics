import { useEffect, useState, useCallback } from "react";
import {
  Activity, Car, Bike, ArrowDownToLine, ArrowUpFromLine,
  RefreshCw, Database, LayoutDashboard
} from "lucide-react";
import "./App.css";
import FrameChart from "./FrameChart";

const API = "http://127.0.0.1:5000";
const REFRESH_INTERVAL = 3000;

function App() {
  const [page, setPage] = useState("dashboard");
  const [run, setRun] = useState(null); 
  const [events, setEvents] = useState([]);
  const [runs, setRuns] = useState([]);
  const [selectedRunId, setSelectedRunId] = useState("");
  const [vehicles, setVehicles] = useState([]);
  const [runEvents, setRunEvents] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [detailsLoading, setDetailsLoading] = useState(false);


  const loadDashboard = useCallback(async (showLoader = false) => {
    if (showLoader) setLoading(true);

    try {
      const [dashboardResponse, runsResponse] = await Promise.all([
        fetch(`${API}/api/dashboard`, { cache: "no-store" }),
        fetch(`${API}/api/runs`, { cache: "no-store" })
      ]);

      if (!dashboardResponse.ok || !runsResponse.ok) {
        throw new Error("Dashboard API request failed");
      }

      const dashboardData = await dashboardResponse.json();
      const historyData = await runsResponse.json();

      setRun(dashboardData.run || null);
      setEvents(dashboardData.events || []);
      setRuns(Array.isArray(historyData) ? historyData : []);


      if (dashboardData.run?.run_id) {
        setSelectedRunId(current =>
          current || String(dashboardData.run.run_id)
        );
      }

      setError("");
    } catch (err) {
      console.error("Dashboard loading error:", err);
      setError("Backend connection failed. Check Flask server on port 5000.");
    } finally {
      setLoading(false);
    }
  }, []);


  const loadRunDetails = useCallback(async (id, showLoader = false) => {
    if (!id) return;

    if (showLoader) setDetailsLoading(true);

    try {
      const [vehiclesResponse, eventsResponse] = await Promise.all([
        fetch(`${API}/api/runs/${id}/vehicles`, { cache: "no-store" }),
        fetch(`${API}/api/runs/${id}/events`, { cache: "no-store" })
      ]);

      if (!vehiclesResponse.ok || !eventsResponse.ok) {
        throw new Error("Could not load run details");
      }

      const vehicleData = await vehiclesResponse.json();
      const eventData = await eventsResponse.json();

      setVehicles(Array.isArray(vehicleData) ? vehicleData : []);
      setRunEvents(Array.isArray(eventData) ? eventData : []);
    } catch (err) {
      console.error("Run details error:", err);
      setError("Could not load vehicle details. Check Flask API.");
    } finally {
      setDetailsLoading(false);
    }
  }, []);


  useEffect(() => {
    loadDashboard(true);

    const timer = setInterval(() => {
      loadDashboard(false);
    }, REFRESH_INTERVAL);

    return () => clearInterval(timer);
  }, [loadDashboard]);


  useEffect(() => {
    if (page === "vehicles" && selectedRunId) {
      loadRunDetails(selectedRunId, true);
    }
  }, [page, selectedRunId, loadRunDetails]);


  useEffect(() => {
    if (page !== "vehicles" || !selectedRunId) return;

    const timer = setInterval(() => {
      loadRunDetails(selectedRunId, false);
    }, REFRESH_INTERVAL);

    return () => clearInterval(timer);
  }, [page, selectedRunId, loadRunDetails]);


  async function handleRefresh() {
    await loadDashboard(true);

    if (page === "vehicles" && selectedRunId) {
      await loadRunDetails(selectedRunId, true);
    }
  }

  const count = (type) =>
    Number(events.find(event => event.event_type === type)?.total || 0);

  const stats = [
    ["Total Detections", run?.total_vehicle_detections ?? 0, Activity, "blue"],
    ["Unique Vehicles", run?.unique_tracked_vehicles ?? 0, Car, "purple"],
    ["Total Cars", run?.total_cars ?? 0, Car, "green"],
    ["Bicycles", run?.total_bicycles ?? 0, Bike, "orange"],
    ["Entry Events", count("Entry"), ArrowDownToLine, "teal"],
    ["Exit Events", count("Exit"), ArrowUpFromLine, "red"]
  ];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Activity size={25} />
          </div>
          <div>
            <h2>Vehicle<span>Analytics</span></h2>
            <p>INTELLIGENCE PLATFORM</p>
          </div>
        </div>

        <p className="side-label">MENU</p>

        <div
          className={`nav-item ${page === "dashboard" ? "active" : ""}`}
          onClick={() => setPage("dashboard")}
        >
          <LayoutDashboard size={19} /> Dashboard
        </div>

        <div
          className={`nav-item ${page === "vehicles" ? "active" : ""}`}
          onClick={() => setPage("vehicles")}
        >
          <Car size={19} /> Vehicle Tracking
        </div>

        <div
          className={`nav-item ${page === "runs" ? "active" : ""}`}
          onClick={() => setPage("runs")}
        >
          <Database size={19} /> Analytics Runs
        </div>

        <div className="sidebar-bottom">
          <div className="system-status">
            <span className="status-dot" />
            <div>
              <strong>System Online</strong>
              <small>Monitoring active</small>
            </div>
          </div>
          <p>Vehicle Analytics v1.0</p>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <p className="breadcrumb">
              Pages / {
                page === "dashboard"
                  ? "Dashboard"
                  : page === "vehicles"
                    ? "Vehicle Tracking"
                    : "Analytics Runs"
              }
            </p>

            <h1>
              {
                page === "dashboard"
                  ? "Vehicle Analytics Dashboard"
                  : page === "vehicles"
                    ? "Vehicle Tracking"
                    : "Analytics Run History"
              }
            </h1>

            <p className="subtitle">
              Vehicle detection and traffic monitoring platform
            </p>
          </div>

          <button
            className="refresh-btn"
            onClick={handleRefresh}
            disabled={loading}
          >
            <RefreshCw size={17} /> Refresh Data
          </button>
        </header>

        {error && <div className="error-banner">{error}</div>}


        {page === "dashboard" && (
          <>
            <section className="section-heading">
              <div>
                <h2>Traffic Overview</h2>
                <p>Latest analytics run statistics</p>
              </div>

              <span className="live-badge">
                <span className="status-dot" /> LIVE DATABASE UPDATES
              </span>
            </section>

            <section className="stats-grid">
              {stats.map(([title, value, Icon, color]) => (
                <div className="stat-card" key={title}>
                  <div className={`stat-icon ${color}`}>
                    <Icon size={22} />
                  </div>
                  <p>{title}</p>
                  <h3>
                    {loading ? "..." : Number(value).toLocaleString()}
                  </h3>
                  <small>Latest recorded run</small>
                </div>
              ))}
            </section>

            <section className="content-grid">
              <div className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Latest Analytics Run</h2>
                    <p>Video processing summary</p>
                  </div>
                  <Activity />
                </div>

                {run ? (
                  <>
                    <div className="run-id">RUN #{run.run_id}</div>

                    <div className="run-details">
                      <div>
                        <span>Total Frames Processed</span>
                        <strong>{run.total_frames}</strong>
                      </div>

                      <div>
                        <span>Started At</span>
                        <strong>{run.started_at}</strong>
                      </div>

                      <div>
                        <span>Completed At</span>
                        <strong>{run.completed_at || "In progress"}</strong>
                      </div>

                      <div>
                        <span>Video Source</span>
                        <strong className="video-path">{run.video_path}</strong>
                      </div>
                    </div>
                  </>
                ) : (
                  <p className="empty-state">No analytics runs found</p>
                )}
              </div>

              <div className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Line Crossing Events</h2>
                    <p>Vehicle movement analytics</p>
                  </div>
                  <ArrowUpFromLine />
                </div>

                <div className="event-counts">
                  <div className="event-box entry">
                    <ArrowDownToLine />
                    <span>Entry</span>
                    <strong>{count("Entry")}</strong>
                  </div>

                  <div className="event-box exit">
                    <ArrowUpFromLine />
                    <span>Exit</span>
                    <strong>{count("Exit")}</strong>
                  </div>
                </div>

                <div className="event-note">
                  Events retrieved from PostgreSQL
                </div>
              </div>
            </section>

            <FrameChart runId={run?.run_id} />
          </>
        )}


        {page === "vehicles" && (
          <>
            <section className="panel data-panel">
              <div className="panel-heading">
                <div>
                  <h2>Tracked Vehicles</h2>
                  <p>Vehicle records retrieved from PostgreSQL</p>
                </div>
                <Car />
              </div>

              <div className="filter-row">
                <label>Select Analytics Run</label>

                <select
                  value={selectedRunId}
                  onChange={event => setSelectedRunId(event.target.value)}
                >
                  {runs.map(item => (
                    <option key={item.run_id} value={item.run_id}>
                      Run #{item.run_id}
                    </option>
                  ))}
                </select>

                <span className="record-count">
                  {vehicles.length} vehicles
                </span>
              </div>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Tracker ID</th>
                      <th>Vehicle Type</th>
                      <th>First Seen</th>
                      <th>Last Seen</th>
                    </tr>
                  </thead>

                  <tbody>
                    {vehicles.map(vehicle => (
                      <tr key={vehicle.track_record_id}>
                        <td>#{vehicle.tracker_id}</td>
                        <td>
                          <span className="type-badge">
                            {vehicle.vehicle_class}
                          </span>
                        </td>
                        <td>{vehicle.first_seen || "-"}</td>
                        <td>{vehicle.last_seen || "-"}</td>
                      </tr>
                    ))}

                    {!detailsLoading && vehicles.length === 0 && (
                      <tr>
                        <td colSpan="4">
                          No vehicle records found for this run.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>

                {detailsLoading && (
                  <p className="empty-state">Loading vehicle records...</p>
                )}
              </div>
            </section>

            <section className="panel data-panel">
              <div className="panel-heading">
                <div>
                  <h2>Line Crossing Events</h2>
                  <p>Entry and exit records for selected run</p>
                </div>
                <ArrowUpFromLine />
              </div>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Event ID</th>
                      <th>Tracker ID</th>
                      <th>Event Type</th>
                      <th>Frame Number</th>
                      <th>Event Time</th>
                    </tr>
                  </thead>

                  <tbody>
                    {runEvents.map(event => (
                      <tr key={event.event_id}>
                        <td>#{event.event_id}</td>
                        <td>{event.tracker_id ?? "-"}</td>
                        <td>
                          <span
                            className={`type-badge ${
                              event.event_type === "Entry"
                                ? "entry-text"
                                : "exit-text"
                            }`}
                          >
                            {event.event_type}
                          </span>
                        </td>
                        <td>{event.frame_number ?? "-"}</td>
                        <td>{event.event_time || "-"}</td>
                      </tr>
                    ))}

                    {!detailsLoading && runEvents.length === 0 && (
                      <tr>
                        <td colSpan="5">
                          No crossing events found for this run.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}


        {page === "runs" && (
          <>
            <section className="stats-grid">
              <div className="stat-card">
                <div className="stat-icon blue">
                  <Database />
                </div>
                <p>Total Analytics Runs</p>
                <h3>{runs.length}</h3>
                <small>Saved in PostgreSQL</small>
              </div>

              <div className="stat-card">
                <div className="stat-icon green">
                  <Activity />
                </div>
                <p>Latest Run ID</p>
                <h3>{run?.run_id ?? "-"}</h3>
                <small>Most recent session</small>
              </div>
            </section>

            <section className="panel data-panel">
              <div className="panel-heading">
                <div>
                  <h2>All Analytics Runs</h2>
                  <p>Previously processed video sessions</p>
                </div>
                <Database />
              </div>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Run ID</th>
                      <th>Frames</th>
                      <th>Detections</th>
                      <th>Unique Vehicles</th>
                      <th>Cars</th>
                      <th>Bicycles</th>
                      <th>Entry</th>
                      <th>Exit</th>
                      <th>Status</th>
                    </tr>
                  </thead>

                  <tbody>
                    {runs.map(item => (
                      <tr key={item.run_id}>
                        <td>#{item.run_id}</td>
                        <td>{item.total_frames}</td>
                        <td>{item.total_vehicle_detections}</td>
                        <td>{item.unique_tracked_vehicles}</td>
                        <td>{item.total_cars}</td>
                        <td>{item.total_bicycles}</td>
                        <td>{item.entry_count}</td>
                        <td>{item.exit_count}</td>
                        <td>
                          <span className="completed-badge">
                            {item.completed_at ? "Completed" : "Processing"}
                          </span>
                        </td>
                      </tr>
                    ))}

                    {!loading && runs.length === 0 && (
                      <tr>
                        <td colSpan="9">No run history available</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>

            <FrameChart runId={run?.run_id} />
          </>
        )}

        <footer>DeepStream + Flask + PostgreSQL + React</footer>
      </main>
    </div>
  );
}

export default App;
