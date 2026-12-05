
CREATE TABLE IF NOT EXISTS analytics_runs (
    id SERIAL PRIMARY KEY,
    run_name VARCHAR(150),
    source_type VARCHAR(50) DEFAULT 'RTSP',
    source_url TEXT,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    status VARCHAR(30) DEFAULT 'running'
);

CREATE TABLE IF NOT EXISTS vehicle_tracks (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analytics_runs(id),
    track_id BIGINT NOT NULL,
    vehicle_class VARCHAR(50),
    confidence FLOAT,
    first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_seen TIMESTAMP,
    UNIQUE(run_id, track_id)
);

CREATE TABLE IF NOT EXISTS crossing_events (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analytics_runs(id),
    track_id BIGINT,
    direction VARCHAR(20),
    event_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS frame_stats (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analytics_runs(id),
    frame_number BIGINT,
    total_vehicles INTEGER DEFAULT 0,
    processing_fps FLOAT,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_vehicle_tracks_run
ON vehicle_tracks(run_id);

CREATE INDEX IF NOT EXISTS idx_crossing_events_run
ON crossing_events(run_id);

CREATE INDEX IF NOT EXISTS idx_frame_stats_run
ON frame_stats(run_id);

-- Sample data for demonstration

INSERT INTO analytics_runs (run_name, source_type, status)
VALUES ('Demo Traffic Analytics', 'RTSP', 'completed');

INSERT INTO vehicle_tracks
(run_id, track_id, vehicle_class, confidence)
VALUES
(1, 101, 'Car', 0.95),
(1, 102, 'Bus', 0.91),
(1, 103, 'Truck', 0.89);

INSERT INTO crossing_events
(run_id, track_id, direction)
VALUES
(1, 101, 'IN'),
(1, 102, 'OUT');

INSERT INTO frame_stats
(run_id, frame_number, total_vehicles, processing_fps)
VALUES
(1, 100, 3, 25.5),
(1, 200, 4, 26.2);
EOF
