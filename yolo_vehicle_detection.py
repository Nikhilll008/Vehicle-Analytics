import cv2
from ultralytics import YOLO
from collections import Counter

INPUT_VIDEO = "mediamtx/videos/indian_traffic.mp4.mp4"
OUTPUT_VIDEO = "outputs/yolo_vehicle_analytics.mp4"

print("Loading YOLOv8n...")
model = YOLO("yolov8n.pt")

cap = cv2.VideoCapture(INPUT_VIDEO)

if not cap.isOpened():
    raise RuntimeError("Cannot open input video")

fps = cap.get(cv2.CAP_PROP_FPS)
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

if fps <= 0:
    fps = 25

writer = cv2.VideoWriter(
    OUTPUT_VIDEO,
    cv2.VideoWriter_fourcc(*"mp4v"),
    fps,
    (width, height)
)

if not writer.isOpened():
    raise RuntimeError("Cannot create output video")

unique_tracks = set()
class_counts = Counter()
total_detections = 0
processed_frames = 0

print("Starting vehicle detection and tracking...")
print("Input:", INPUT_VIDEO)
print("Resolution:", width, "x", height)
print("Total frames:", total_frames)

try:
    results = model.track(
        source=INPUT_VIDEO,
        stream=True,
        persist=True,
        tracker="bytetrack.yaml",
        device=0,
        imgsz=480,
        conf=0.35,
        iou=0.5,
        max_det=100,
        half=True,
        verbose=False
    )

    for result in results:
        annotated_frame = result.plot()
        writer.write(annotated_frame)

        processed_frames += 1

        if result.boxes is not None:
            total_detections += len(result.boxes)

            for box in result.boxes:
                class_id = int(box.cls[0])
                class_name = model.names[class_id]

                if class_name in ["car", "bus", "truck", "motorcycle"]:
                    class_counts[class_name] += 1

                if box.id is not None:
                    unique_tracks.add(int(box.id[0]))

        if processed_frames % 100 == 0:
            print(
                f"Processed {processed_frames}/{total_frames} frames | "
                f"Detections: {total_detections} | "
                f"Unique tracks: {len(unique_tracks)}"
            )

finally:
    cap.release()
    writer.release()

print("\n========== YOLO VEHICLE ANALYTICS ==========")
print("Frames processed:", processed_frames)
print("Total detections:", total_detections)
print("Unique tracked vehicles:", len(unique_tracks))

for name, count in class_counts.items():
    print(f"{name}: {count} detections")

print("Output video:", OUTPUT_VIDEO)
print("============================================")
