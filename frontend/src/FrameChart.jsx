import { useEffect, useState } from "react";

const API = "http://127.0.0.1:5000";
const REFRESH_INTERVAL = 3000;

export default function FrameChart({ runId }) {
  const [frames, setFrames] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!runId) {
      setFrames([]);
      return;
    }

    let active = true;

    async function loadFrames(showLoader = false) {
      if (showLoader) setLoading(true);

      try {
        const response = await fetch(
          `${API}/api/runs/${runId}/frames`,
          { cache: "no-store" }
        );

        if (!response.ok) {
          throw new Error("Frame API request failed");
        }

        const data = await response.json();

        if (active) {
          setFrames(Array.isArray(data) ? data : []);
          setError("");
        }
      } catch (err) {
        console.error("Frame chart error:", err);

        if (active) {
          setError("Unable to load frame analytics. Check Flask API.");
        }
      } finally {
        if (active && showLoader) {
          setLoading(false);
        }
      }
    }


    loadFrames(true);


    const timer = setInterval(() => {
      loadFrames(false);
    }, REFRESH_INTERVAL);

    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [runId]);

  const sampled = frames.filter((_, i) => {
    const step = Math.max(1, Math.ceil(frames.length / 60));
    return i % step === 0 || i === frames.length - 1;
  });

  const width = 800;
  const height = 260;
  const pad = 35;

  const maxValue = Math.max(
    1,
    ...sampled.map(f => Number(f.vehicle_detection_count || 0)),
    ...sampled.map(f => Number(f.unique_vehicle_count || 0))
  );

  const getPoints = key =>
    sampled.map((f, i) => {
      const x =
        pad +
        (i / Math.max(1, sampled.length - 1)) * (width - 2 * pad);

      const y =
        height -
        pad -
        (Number(f[key] || 0) / maxValue) * (height - 2 * pad);

      return `${x},${y}`;
    }).join(" ");

  return (
    <section className="panel frame-chart">
      <div className="panel-heading">
        <div>
          <h2>Frame-wise Vehicle Analytics</h2>
          <p>
            Vehicle activity across processed video frames — Run #{runId}
          </p>
        </div>
      </div>

      {loading && <p className="empty-state">Loading chart...</p>}
      {error && <p className="empty-state">{error}</p>}

      {!loading && !error && frames.length > 0 && (
        <>
          <div className="chart-legend">
            <span>
              <i className="legend-blue" /> Vehicle Detections
            </span>
            <span>
              <i className="legend-green" /> Unique Vehicles
            </span>
          </div>

          <div className="chart-scroll">
            <svg
              viewBox={`0 0 ${width} ${height}`}
              className="analytics-svg"
            >
              {[0, 1, 2, 3, 4].map(i => {
                const y = pad + i * (height - 2 * pad) / 4;

                return (
                  <line
                    key={i}
                    x1={pad}
                    y1={y}
                    x2={width - pad}
                    y2={y}
                    stroke="#e5eaf2"
                    strokeWidth="1"
                  />
                );
              })}

              <polyline
                points={getPoints("vehicle_detection_count")}
                fill="none"
                stroke="#2563eb"
                strokeWidth="2.5"
                strokeLinejoin="round"
                strokeLinecap="round"
              />

              <polyline
                points={getPoints("unique_vehicle_count")}
                fill="none"
                stroke="#16a36a"
                strokeWidth="2.5"
                strokeLinejoin="round"
                strokeLinecap="round"
              />

              <text
                x={pad}
                y={height - 5}
                fontSize="12"
                fill="#64748b"
              >
                Frame {sampled[0]?.frame_number ?? 0}
              </text>

              <text
                x={width - pad}
                y={height - 5}
                textAnchor="end"
                fontSize="12"
                fill="#64748b"
              >
                Frame {sampled[sampled.length - 1]?.frame_number ?? 0}
              </text>
            </svg>
          </div>

          <p className="chart-footer">
            Total recorded frames: {frames.length}
          </p>
        </>
      )}

      {!loading && !error && frames.length === 0 && (
        <p className="empty-state">
          No frame statistics found for this run.
        </p>
      )}
    </section>
  );
}
