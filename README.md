# Vehicle Analytics – Real-Time Vehicle Detection and Tracking

## Project Overview
Vehicle Analytics is a real-time vehicle detection and tracking system. It processes traffic video streams and detects vehicles using computer vision technology.

The project provides vehicle tracking and traffic analytics through a web-based dashboard.

## Technologies Used
- Python
- NVIDIA DeepStream 8.0
- YOLOv8
- OpenCV
- Flask
- React.js
- PostgreSQL
- Docker
- FFmpeg
- MediaMTX

## Key Features
- Real-time vehicle detection
- Vehicle tracking with unique IDs
- Vehicle classification
- Traffic entry and exit analytics
- RTSP video streaming
- Live monitoring dashboard
- Backend API for analytics data

## Project Structure
```text
Vehicle-Analytics/
│
├── backend/
├── database/
├── deepstream/
├── frontend/
├── mediamtx/
├── yolo_vehicle_detection.py
├── yolov8n.pt
├── README.md
└── .gitignore
```

## How to Run

### 1. Start DeepStream Container
```bash
sudo docker start deepstream
```

### 2. Open Container
```bash
sudo docker exec -it deepstream bash
```

### 3. Navigate to Project
```bash
cd /workspace/Vehicle-Analytics
```

### 4. Run Vehicle Analytics
```bash
/opt/pyds/bin/python deepstream/src/vehicle_analytics.py
```

### 5. Check Backend API
```bash
curl http://127.0.0.1:5000/api/dashboard
```

## Project Purpose
The main purpose of this project is to automate vehicle detection, tracking, and traffic monitoring using computer vision and real-time video processing.

---

**Developed for learning and practical experience in Computer Vision, Python, and Full-Stack Development.**
