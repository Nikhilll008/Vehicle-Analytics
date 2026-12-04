import os
import sys
import gi
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_batch

gi.require_version("Gst", "1.0")
gi.require_version("GstRtsp", "1.0")
from gi.repository import Gst, GLib, GstRtsp

import pyds






VIDEO_PATH = "rtsp://mediamtx:8554/traffic"
VIDEO_OUTPUT_URL = "rtsp://mediamtx:8554/annotated"

PGIE_CONFIG = (
    "/workspace/Vehicle-Analytics/"
    "deepstream/config/config_infer_primary_vehicle.txt"
)

TRACKER_CONFIG = (
    "/workspace/Vehicle-Analytics/"
    "deepstream/config/config_tracker_NvDCF_perf.yml"
)

ANALYTICS_CONFIG = (
    "/workspace/Vehicle-Analytics/"
    "deepstream/config/config_nvdsanalytics.txt"
)

TRACKER_LIBRARY = (
    "/opt/nvidia/deepstream/deepstream-8.0/"
    "lib/libnvds_nvmultiobjecttracker.so"
)

CLASS_NAMES = {
    0: "Car",
    1: "Bicycle",
    2: "Person",
    3: "Road Sign"
}

VEHICLE_CLASSES = {"Car", "Bicycle"}

UNTRACKED_OBJECT_ID = 0xFFFFFFFFFFFFFFFF

FRAME_META_TYPE = (
    pyds.NvDsMetaType.NVDS_FRAME_META_NVDSANALYTICS
)

OBJECT_META_TYPE = (
    pyds.NvDsMetaType.NVDS_OBJ_META_NVDSANALYTICS
)






DB_CONFIG = {
    "host": "vehicle-postgres",
    "port": 5432,
    "database": "vehicle_analytics",
    "user": "vehicle_user",
    "password": "Vehicle12345"
}

db_conn = None
run_id = None
db_finalized = False


pending_tracks = {}
pending_events = []
pending_frames = []

DB_BATCH_SIZE = 100






analytics = {
    "total_frames": 0,
    "total_vehicle_detections": 0,

    "unique_ids": set(),
    "cars": set(),
    "bicycles": set(),

    "entry_ids": set(),
    "exit_ids": set(),

    "crossing_events": set(),

    "frame_meta_count": 0,
    "object_meta_count": 0
}






def connect_database():

    global db_conn, run_id

    print("\n[DATABASE] Connecting to PostgreSQL...")

    db_conn = psycopg2.connect(**DB_CONFIG)

    cursor = db_conn.cursor()

    cursor.execute(
        """
        INSERT INTO analytics_runs (video_path)
        VALUES (%s)
        RETURNING run_id
        """,
        (VIDEO_PATH,)
    )

    run_id = cursor.fetchone()[0]

    db_conn.commit()
    cursor.close()

    print("[DATABASE] Connected successfully.")
    print(f"[DATABASE] Analytics Run ID: {run_id}")


def flush_database():

    global pending_tracks
    global pending_events
    global pending_frames

    if db_conn is None or db_conn.closed:
        return

    if not pending_tracks and not pending_events and not pending_frames:
        return

    cursor = db_conn.cursor()

    try:


        if pending_tracks:

            track_rows = [
                (run_id, tracker_id, vehicle_class)
                for tracker_id, vehicle_class in pending_tracks.items()
            ]

            execute_batch(
                cursor,
                """
                INSERT INTO vehicle_tracks
                    (run_id, tracker_id, vehicle_class)
                VALUES (%s, %s, %s)
                ON CONFLICT (run_id, tracker_id)
                DO UPDATE SET
                    last_seen = CURRENT_TIMESTAMP
                """,
                track_rows
            )


        if pending_events:

            execute_batch(
                cursor,
                """
                INSERT INTO crossing_events
                    (run_id, tracker_id, event_type, frame_number)
                VALUES (%s, %s, %s, %s)
                """,
                pending_events
            )


        if pending_frames:

            execute_batch(
                cursor,
                """
                INSERT INTO frame_stats
                    (
                        run_id,
                        frame_number,
                        vehicle_detection_count,
                        unique_vehicle_count
                    )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (run_id, frame_number)
                DO UPDATE SET
                    vehicle_detection_count =
                        EXCLUDED.vehicle_detection_count,
                    unique_vehicle_count =
                        EXCLUDED.unique_vehicle_count
                """,
                pending_frames
            )

        db_conn.commit()

        print(
            f"[DATABASE] Batch saved | "
            f"Tracks={len(pending_tracks)} | "
            f"Events={len(pending_events)} | "
            f"Frames={len(pending_frames)}"
        )

        pending_tracks.clear()
        pending_events.clear()
        pending_frames.clear()

    except Exception as error:

        db_conn.rollback()

        print("[DATABASE ERROR] Batch save failed:", error)
        raise

    finally:
        cursor.close()


def finish_database():

    global db_finalized

    if db_conn is None or db_conn.closed or db_finalized:
        return

    try:


        flush_database()

        cursor = db_conn.cursor()

        cursor.execute(
            """
            UPDATE analytics_runs
            SET
                total_frames = %s,
                total_vehicle_detections = %s,
                unique_tracked_vehicles = %s,
                total_cars = %s,
                total_bicycles = %s,
                entry_count = %s,
                exit_count = %s,
                completed_at = CURRENT_TIMESTAMP
            WHERE run_id = %s
            """,
            (
                analytics["total_frames"],
                analytics["total_vehicle_detections"],
                len(analytics["unique_ids"]),
                len(analytics["cars"]),
                len(analytics["bicycles"]),
                len(analytics["entry_ids"]),
                len(analytics["exit_ids"]),
                run_id
            )
        )

        db_conn.commit()
        cursor.close()

        db_finalized = True

        print(
            f"\n[DATABASE] Run {run_id} summary saved successfully."
        )

    except Exception as error:

        db_conn.rollback()
        print("[DATABASE ERROR] Final summary failed:", error)


def close_database():

    global db_conn

    if db_conn is not None and not db_conn.closed:
        db_conn.close()
        print("[DATABASE] Connection closed.")






def print_section(title):

    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)


def convert_to_list(value):

    if value is None:
        return []

    if isinstance(value, str):
        return [value]

    try:
        return list(value)
    except TypeError:
        return [value]


def print_analytics_values(title, values):

    if values:
        print(f"{title}: {values}")






def read_frame_analytics(frame_meta):

    l_user = frame_meta.frame_user_meta_list

    while l_user is not None:

        try:

            user_meta = pyds.NvDsUserMeta.cast(l_user.data)

            meta_type = user_meta.base_meta.meta_type

            if meta_type == FRAME_META_TYPE:

                analytics["frame_meta_count"] += 1

                frame_analytics = (
                    pyds.NvDsAnalyticsFrameMeta.cast(
                        user_meta.user_meta_data
                    )
                )

                print_analytics_values(
                    "Frame cumulative line counts",
                    frame_analytics.objLCCumCnt
                )

                print_analytics_values(
                    "Frame current line counts",
                    frame_analytics.objLCCurrCnt
                )

        except StopIteration:
            break

        except Exception as error:
            print("[FRAME META ERROR]", error)

        try:
            l_user = l_user.next
        except StopIteration:
            break






def read_object_analytics(
    obj_meta,
    tracking_id,
    class_name,
    frame_number
):

    l_user = obj_meta.obj_user_meta_list

    while l_user is not None:

        try:

            user_meta = pyds.NvDsUserMeta.cast(l_user.data)

            meta_type = user_meta.base_meta.meta_type

            if meta_type == OBJECT_META_TYPE:

                analytics["object_meta_count"] += 1

                obj_analytics = (
                    pyds.NvDsAnalyticsObjInfo.cast(
                        user_meta.user_meta_data
                    )
                )

                line_status = convert_to_list(
                    obj_analytics.lcStatus
                )

                direction_status = convert_to_list(
                    obj_analytics.dirStatus
                )

                roi_status = convert_to_list(
                    obj_analytics.roiStatus
                )

                if line_status:

                    print(
                        f"[LINE CROSSING] "
                        f"ID={tracking_id}, "
                        f"Class={class_name}, "
                        f"Status={line_status}"
                    )

                if direction_status:

                    print(
                        f"[DIRECTION] "
                        f"ID={tracking_id}, "
                        f"Direction={direction_status}"
                    )

                if roi_status:

                    print(
                        f"[ROI] "
                        f"ID={tracking_id}, "
                        f"ROI={roi_status}"
                    )


                for status in line_status:

                    label = str(status).strip()
                    label_lower = label.lower()

                    event = (tracking_id, label)

                    if event in analytics["crossing_events"]:
                        continue

                    analytics["crossing_events"].add(event)

                    if "entry" in label_lower:

                        analytics["entry_ids"].add(tracking_id)

                        pending_events.append(
                            (run_id, int(tracking_id), "Entry", frame_number)
                        )

                    elif "exit" in label_lower:

                        analytics["exit_ids"].add(tracking_id)

                        pending_events.append(
                            (run_id, int(tracking_id), "Exit", frame_number)
                        )

        except StopIteration:
            break

        except Exception as error:
            print("[OBJECT META ERROR]", error)

        try:
            l_user = l_user.next
        except StopIteration:
            break






def on_buffer(pad, info, user_data):

    gst_buffer = info.get_buffer()

    if not gst_buffer:
        return Gst.PadProbeReturn.OK

    batch_meta = pyds.gst_buffer_get_nvds_batch_meta(
        hash(gst_buffer)
    )

    if not batch_meta:
        return Gst.PadProbeReturn.OK

    l_frame = batch_meta.frame_meta_list

    while l_frame is not None:

        try:

            frame_meta = pyds.NvDsFrameMeta.cast(l_frame.data)

            analytics["total_frames"] += 1

            frame_number = int(frame_meta.frame_num)

            frame_vehicle_ids = set()
            frame_detection_count = 0

            read_frame_analytics(frame_meta)

            l_obj = frame_meta.obj_meta_list

            while l_obj is not None:

                try:

                    obj_meta = pyds.NvDsObjectMeta.cast(l_obj.data)

                    class_id = obj_meta.class_id

                    class_name = CLASS_NAMES.get(
                        class_id,
                        f"Unknown-{class_id}"
                    )

                    if class_name in VEHICLE_CLASSES:

                        analytics["total_vehicle_detections"] += 1
                        frame_detection_count += 1

                        tracking_id = int(obj_meta.object_id)


                        if tracking_id != UNTRACKED_OBJECT_ID:
                            obj_meta.text_params.display_text = (
                                f"{class_name} ID:{tracking_id}"
                            )
                        else:
                            obj_meta.text_params.display_text = (
                                f"{class_name} ID:N/A"
                            )

                        obj_meta.rect_params.border_width = 3

                        if tracking_id != UNTRACKED_OBJECT_ID:

                            analytics["unique_ids"].add(tracking_id)

                            frame_vehicle_ids.add(tracking_id)

                            if class_name == "Car":
                                analytics["cars"].add(tracking_id)

                            elif class_name == "Bicycle":
                                analytics["bicycles"].add(tracking_id)


                            pending_tracks[tracking_id] = class_name

                            read_object_analytics(
                                obj_meta,
                                tracking_id,
                                class_name,
                                frame_number
                            )

                except StopIteration:
                    break

                except Exception as error:
                    print("[OBJECT PROCESSING ERROR]", error)

                try:
                    l_obj = l_obj.next
                except StopIteration:
                    break


            pending_frames.append(
                (
                    run_id,
                    frame_number,
                    frame_detection_count,
                    len(frame_vehicle_ids)
                )
            )


            if analytics["total_frames"] % DB_BATCH_SIZE == 0:
                flush_database()


            if analytics["total_frames"] % 100 == 0:

                print(
                    f"[PROGRESS] "
                    f"Frames={analytics['total_frames']} | "
                    f"Detections={analytics['total_vehicle_detections']} | "
                    f"Tracked IDs={len(analytics['unique_ids'])}"
                )

        except StopIteration:
            break

        except Exception as error:
            print("[FRAME PROCESSING ERROR]", error)

        try:
            l_frame = l_frame.next
        except StopIteration:
            break

    return Gst.PadProbeReturn.OK






def create_element(factory_name, element_name):

    element = Gst.ElementFactory.make(
        factory_name,
        element_name
    )

    if not element:
        raise RuntimeError(
            f"Unable to create GStreamer element: {factory_name}"
        )

    return element





def on_rtsp_pad_added(source, source_pad, depay):

    caps = source_pad.get_current_caps()

    if not caps:
        caps = source_pad.query_caps(None)

    if not caps or caps.get_size() == 0:
        return

    structure = caps.get_structure(0)

    media_type = structure.get_name()
    media = structure.get_string("media")
    encoding = structure.get_string("encoding-name")

    if media_type != "application/x-rtp":
        return

    if media != "video" or encoding != "H264":
        return

    sink_pad = depay.get_static_pad("sink")

    if sink_pad.is_linked():
        return

    result = source_pad.link(sink_pad)

    if result == Gst.PadLinkReturn.OK:
        print("[SUCCESS] RTSP H264 stream connected.")
    else:
        print("[ERROR] RTSP pad linking failed:", result)





def print_summary():

    print_section("VEHICLE ANALYTICS SUMMARY")

    print("Database Run ID:", run_id)

    print("Total frames processed:", analytics["total_frames"])

    print(
        "Total vehicle detections:",
        analytics["total_vehicle_detections"]
    )

    print(
        "Unique tracked vehicles:",
        len(analytics["unique_ids"])
    )

    print("Unique cars:", len(analytics["cars"]))

    print("Unique bicycles:", len(analytics["bicycles"]))

    print("-" * 60)

    print("Entry Count:", len(analytics["entry_ids"]))

    print("Exit Count:", len(analytics["exit_ids"]))

    print(
        "Total line crossing events:",
        len(analytics["crossing_events"])
    )

    print("-" * 60)

    print(
        "Frames with analytics metadata:",
        analytics["frame_meta_count"]
    )

    print(
        "Object analytics metadata records:",
        analytics["object_meta_count"]
    )

    print("=" * 60)






def bus_call(bus, message, loop):

    message_type = message.type

    if message_type == Gst.MessageType.EOS:

        print("\n[INFO] End of video reached.")

        try:
            finish_database()
        except Exception as error:
            print("[DATABASE ERROR]", error)

        print_summary()

        loop.quit()

    elif message_type == Gst.MessageType.ERROR:

        error, debug_info = message.parse_error()

        print("\n[GSTREAMER ERROR]", error)

        if debug_info:
            print("[DEBUG]", debug_info)

        try:
            finish_database()
        except Exception as db_error:
            print("[DATABASE ERROR]", db_error)

        loop.quit()

    return True






def build_pipeline():

    print_section("BUILDING DEEPSTREAM RTSP PIPELINE")

    required_files = [
        PGIE_CONFIG,
        TRACKER_CONFIG,
        ANALYTICS_CONFIG,
        TRACKER_LIBRARY
    ]

    for file_path in required_files:
        if not os.path.exists(file_path):
            raise FileNotFoundError(
                f"Required file not found: {file_path}"
            )

    pipeline = Gst.Pipeline.new("vehicle-analytics-pipeline")

    if not pipeline:
        raise RuntimeError("Unable to create pipeline")


    source = create_element("rtspsrc", "rtsp-source")
    depay = create_element("rtph264depay", "h264-depay")
    parser = create_element("h264parse", "h264-parser")
    decoder = create_element("avdec_h264", "h264-decoder")

    queue = create_element("queue", "video-queue")
    converter = create_element("nvvideoconvert", "video-converter")
    caps_filter = create_element("capsfilter", "video-caps-filter")
    streammux = create_element("nvstreammux", "stream-muxer")
    pgie = create_element("nvinfer", "primary-inference")
    tracker = create_element("nvtracker", "object-tracker")

    analytics_element = create_element(
        "nvdsanalytics",
        "vehicle-analytics"
    )


    osd = create_element("nvdsosd", "onscreen-display")
    output_converter = create_element(
        "nvvideoconvert",
        "output-video-converter"
    )
    output_caps_filter = create_element(
        "capsfilter",
        "output-video-caps"
    )
    display_sink = create_element("waylandsink", "video-display")




    source.set_property("location", VIDEO_PATH)
    source.set_property("latency", 200)
    source.set_property(
        "protocols",
        GstRtsp.RTSPLowerTrans.TCP
    )

    source.connect(
        "pad-added",
        on_rtsp_pad_added,
        depay
    )


    caps = Gst.Caps.from_string(
        "video/x-raw(memory:NVMM), format=NV12"
    )

    caps_filter.set_property("caps", caps)


    streammux.set_property("width", 1280)
    streammux.set_property("height", 720)
    streammux.set_property("batch-size", 1)
    streammux.set_property("live-source", 1)
    streammux.set_property("batched-push-timeout", 40000)

    pgie.set_property(
        "config-file-path",
        PGIE_CONFIG
    )

    tracker.set_property(
        "ll-lib-file",
        TRACKER_LIBRARY
    )

    tracker.set_property(
        "ll-config-file",
        TRACKER_CONFIG
    )

    tracker.set_property("tracker-width", 960)
    tracker.set_property("tracker-height", 544)
    tracker.set_property("gpu-id", 0)

    analytics_element.set_property(
        "config-file",
        ANALYTICS_CONFIG
    )

    analytics_element.set_property("enable", True)


    osd.set_property("display-bbox", True)
    osd.set_property("display-text", True)
    osd.set_property("process-mode", 1)


    elements = [
        source,
        depay,
        parser,
        decoder,
        queue,
        converter,
        caps_filter,
        streammux,
        pgie,
        tracker,
        analytics_element,
        osd,
        output_converter,
        display_sink
    ]

    for element in elements:
        pipeline.add(element)


    if not depay.link(parser):
        raise RuntimeError("Unable to link depay to parser")

    if not parser.link(decoder):
        raise RuntimeError("Unable to link parser to decoder")

    if not decoder.link(queue):
        raise RuntimeError("Unable to link decoder to queue")

    if not queue.link(converter):
        raise RuntimeError("Unable to link queue to converter")

    if not converter.link(caps_filter):
        raise RuntimeError("Unable to link converter to caps filter")


    caps_src_pad = caps_filter.get_static_pad("src")

    streammux_sink_pad = streammux.request_pad_simple("sink_0")

    if not streammux_sink_pad:
        raise RuntimeError("Unable to request streammux sink_0")

    result = caps_src_pad.link(streammux_sink_pad)

    if result != Gst.PadLinkReturn.OK:
        raise RuntimeError(
            f"Unable to link caps filter to streammux: {result}"
        )


    if not streammux.link(pgie):
        raise RuntimeError("Unable to link streammux to pgie")

    if not pgie.link(tracker):
        raise RuntimeError("Unable to link pgie to tracker")

    if not tracker.link(analytics_element):
        raise RuntimeError("Unable to link tracker to analytics")


    if not analytics_element.link(osd):
        raise RuntimeError("Unable to link analytics to OSD")

    if not osd.link(output_converter):
        raise RuntimeError("Unable to link OSD to output converter")

    if not output_converter.link(display_sink):
        raise RuntimeError("Unable to link output converter to display")

    analytics_src_pad = analytics_element.get_static_pad("src")

    if not analytics_src_pad:
        raise RuntimeError(
            "Unable to get nvdsanalytics source pad"
        )

    analytics_src_pad.add_probe(
        Gst.PadProbeType.BUFFER,
        on_buffer,
        None
    )

    print("[SUCCESS] RTSP pipeline elements linked.")
    print("[SUCCESS] H264 software decoder configured.")
    print("[SUCCESS] Analytics metadata probe attached.")
    print("[SUCCESS] Bounding boxes and tracking labels enabled.")
    print("[SUCCESS] Live detection video display enabled.")

    return pipeline






def main():

    global db_finalized

    Gst.init(None)

    print_section("VEHICLE ANALYTICS SYSTEM")

    print("Video:", VIDEO_PATH)
    print("Detector: TrafficCamNet")
    print("Tracker: NvDCF")
    print("Analytics: nvdsanalytics")
    print("Database: PostgreSQL")

    pipeline = None

    try:


        connect_database()

        pipeline = build_pipeline()

        loop = GLib.MainLoop()

        bus = pipeline.get_bus()

        bus.add_signal_watch()

        bus.connect(
            "message",
            bus_call,
            loop
        )

        print_section("STARTING PIPELINE")

        result = pipeline.set_state(
            Gst.State.PLAYING
        )

        if result == Gst.StateChangeReturn.FAILURE:
            raise RuntimeError(
                "Unable to start DeepStream pipeline"
            )

        print("[SUCCESS] Pipeline started.")
        print("[INFO] Processing video...")

        loop.run()

        pipeline.set_state(Gst.State.NULL)

        print("\nPipeline stopped.")

    except KeyboardInterrupt:

        print("\n[INFO] Interrupted by user.")

        if pipeline:
            pipeline.set_state(Gst.State.NULL)

        finish_database()
        print_summary()

    except Exception as error:

        print("\n[FATAL ERROR]", error)

        if pipeline:
            pipeline.set_state(Gst.State.NULL)

        try:
            finish_database()
        except Exception as db_error:
            print("[DATABASE ERROR]", db_error)

        sys.exit(1)

    finally:

        close_database()






if __name__ == "__main__":
    main()
