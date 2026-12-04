from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
import psycopg2
from psycopg2.extras import RealDictCursor
import os 

app = Flask(__name__)
CORS(app)

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 55432,
    "database": "vehicle_analytics",
    "user": "vehicle_user",
    "password": "Vehicle12345"
}


def get_connection():
    return psycopg2.connect(**DB_CONFIG)



RUNS_QUERY = """
    SELECT
        ar.*,
        COALESCE(fs.total_frames, ar.total_frames, 0) AS total_frames,
        COALESCE(fs.total_detections, ar.total_vehicle_detections, 0)
            AS total_vehicle_detections,
        COALESCE(vt.unique_vehicles, ar.unique_tracked_vehicles, 0)
            AS unique_tracked_vehicles,
        COALESCE(vt.total_cars, ar.total_cars, 0) AS total_cars,
        COALESCE(vt.total_bicycles, ar.total_bicycles, 0)
            AS total_bicycles,
        COALESCE(ev.entry_count, ar.entry_count, 0) AS entry_count,
        COALESCE(ev.exit_count, ar.exit_count, 0) AS exit_count

    FROM analytics_runs ar

    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS total_frames,
            COALESCE(SUM(vehicle_detection_count), 0) AS total_detections
        FROM frame_stats
        WHERE run_id = ar.run_id
    ) fs ON TRUE

    LEFT JOIN LATERAL (
        SELECT
            COUNT(DISTINCT tracker_id) AS unique_vehicles,
            COUNT(DISTINCT tracker_id)
                FILTER (WHERE LOWER(vehicle_class) = 'car') AS total_cars,
            COUNT(DISTINCT tracker_id)
                FILTER (
                    WHERE LOWER(vehicle_class) IN ('bicycle', 'bike')
                ) AS total_bicycles
        FROM vehicle_tracks
        WHERE run_id = ar.run_id
    ) vt ON TRUE

    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) FILTER (
                WHERE event_type = 'Entry'
            ) AS entry_count,
            COUNT(*) FILTER (
                WHERE event_type = 'Exit'
            ) AS exit_count
        FROM crossing_events
        WHERE run_id = ar.run_id
    ) ev ON TRUE
"""


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "status": "success",
        "message": "Vehicle Analytics Flask API is running",
        "health": "/api/health",
        "dashboard": "/api/dashboard"
    })


@app.route("/api/health", methods=["GET"])
def health():
    conn = None
    try:
        conn = get_connection()
        return jsonify({
            "status": "success",
            "message": "Flask API and PostgreSQL connected"
        })
    except Exception as error:
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500
    finally:
        if conn:
            conn.close()


@app.route("/api/dashboard", methods=["GET"])
def dashboard():
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        cursor.execute(
            RUNS_QUERY + " ORDER BY ar.run_id DESC LIMIT 1"
        )
        run = cursor.fetchone()

        if not run:
            return jsonify({
                "run": None,
                "events": []
            })

        cursor.execute("""
            SELECT event_type, COUNT(*) AS total
            FROM crossing_events
            WHERE run_id = %s
            GROUP BY event_type
        """, (run["run_id"],))

        events = cursor.fetchall()

        return jsonify({
            "run": run,
            "events": events
        })

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@app.route("/api/runs", methods=["GET"])
def get_runs():
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        cursor.execute(
            RUNS_QUERY + " ORDER BY ar.run_id DESC"
        )

        return jsonify(cursor.fetchall())

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@app.route("/api/runs/<int:run_id>/vehicles", methods=["GET"])
def get_vehicles(run_id):
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        cursor.execute("""
            SELECT *
            FROM vehicle_tracks
            WHERE run_id = %s
            ORDER BY tracker_id
        """, (run_id,))

        return jsonify(cursor.fetchall())

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@app.route("/api/runs/<int:run_id>/events", methods=["GET"])
def get_events(run_id):
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        cursor.execute("""
            SELECT *
            FROM crossing_events
            WHERE run_id = %s
            ORDER BY event_id DESC
        """, (run_id,))

        return jsonify(cursor.fetchall())

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@app.route("/api/runs/<int:run_id>/frames", methods=["GET"])
def get_frames(run_id):
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        cursor.execute("""
            SELECT *
            FROM frame_stats
            WHERE run_id = %s
            ORDER BY frame_number
        """, (run_id,))

        return jsonify(cursor.fetchall())

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@app.route("/api/video/yolo", methods=["GET"])
def yolo_video():
    project_dir = os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))
    )
    output_dir = os.path.join(project_dir, "outputs")

    return send_from_directory(
        output_dir,
        "yolo_vehicle_analytics.mp4",
        mimetype="video/mp4",
        as_attachment=False
    )


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
