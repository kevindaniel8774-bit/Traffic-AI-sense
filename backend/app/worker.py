import os
import boto3
import cv2
import uuid
import imageio
from rq import get_current_job
from app import database, models
import time
from ultralytics import YOLO
import sentry_sdk

sentry_sdk.init(
    dsn=os.getenv("SENTRY_DSN", ""),
    traces_sample_rate=1.0,
)

# COCO classes: 0=person, 1=bicycle, 2=car, 3=motorcycle, 5=bus, 7=truck
TARGET_CLASSES = [0, 1, 2, 3, 5, 7]

# Load optimized TensorRT engine if available, otherwise fallback to standard PyTorch weights
MODEL_ENGINE = "yolov8n.engine"
MODEL_PT = "yolov8n.pt"

if os.path.exists(MODEL_ENGINE):
    print(f"Loading optimized TensorRT model: {MODEL_ENGINE}")
    model = YOLO(MODEL_ENGINE, task='detect')
else:
    print(f"TensorRT engine not found. Falling back to PyTorch model: {MODEL_PT}")
    model = YOLO(MODEL_PT)

# Virtual line coordinates will be calculated dynamically based on video resolution

def ccw(A, B, C):
    return (C[1]-A[1]) * (B[0]-A[0]) > (B[1]-A[1]) * (C[0]-A[0])

def intersect(A, B, C, D):
    return ccw(A, C, D) != ccw(B, C, D) and ccw(A, B, C) != ccw(A, B, D)

PROCESSED_BUCKET = "processed-videos"

s3_client = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    aws_access_key_id="minioadmin",
    aws_secret_access_key="minioadminpassword"
)

def update_job_status(db_session, job_id, status: models.JobStatus):
    job = db_session.query(models.ProcessingJob).filter(models.ProcessingJob.id == job_id).first()
    if job:
        job.status = status
        db_session.commit()

def process_video(job_id: int, s3_path: str):
    job = get_current_job()
    
    # Initialize DB Session
    db_gen = database.get_db()
    db = next(db_gen)
    
    try:
        update_job_status(db, job_id, models.JobStatus.processing)
        print(f"[{job_id}] Started processing video: {s3_path}")
        
        # Parse S3 path manually
        bucket_name = s3_path.replace("s3://", "").split("/")[0]
        object_key = s3_path.split(f"{bucket_name}/")[1]
        
        # Download the file to local temporary storage
        local_filename = f"/tmp/{object_key}"
        os.makedirs("/tmp", exist_ok=True)
        print(f"[{job_id}] Downloading from MinIO...")
        s3_client.download_file(bucket_name, object_key, local_filename)
        print(f"[{job_id}] Download complete: {local_filename}")
        
        # Open video with OpenCV
        cap = cv2.VideoCapture(local_filename)
        if not cap.isOpened():
            raise Exception("Cannot open video file")
            
        frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        out_filename = f"/tmp/processed_{object_key}"
        # Use imageio to encode in H.264 so it can be played in web browsers natively
        FPS = int(cap.get(cv2.CAP_PROP_FPS))
        if FPS <= 0: FPS = 30
        
        out = imageio.get_writer(out_filename, fps=FPS, codec='libx264', format='FFMPEG', macro_block_size=None)
            
        frame_count = 0
        
        # Fetch job record to get custom line configurations
        job_record = db.query(models.ProcessingJob).filter(models.ProcessingJob.id == job_id).first()
        custom_lines = []
        if job_record and job_record.config and 'lines' in job_record.config:
            for l_conf in job_record.config['lines']:
                start_pt = (int(l_conf['start']['x'] * frame_width), int(l_conf['start']['y'] * frame_height))
                end_pt = (int(l_conf['end']['x'] * frame_width), int(l_conf['end']['y'] * frame_height))
                custom_lines.append((start_pt, end_pt))
                
        # Fallback to default 70% line if no custom lines provided
        if not custom_lines:
            line_y = int(frame_height * 0.7)
            custom_lines.append(((0, line_y), (frame_width, line_y)))
        
        # Tracking dictionaries
        track_history = {}
        counted_ids = set()
        counts = {0:0, 1:0, 2:0, 3:0, 5:0, 7:0}
        
        # Speed & Congestion tracking
        track_speeds = {}
        track_stopped_frames = {}
        stopped_vehicle_ids = set()
        total_speeds = []
        
        # Accuracy Tracking
        total_confidence = 0.0
        total_detections = 0
        
        FRAME_SKIP = 5  # Process 1 frame, skip 4 frames
        tracked_objects = [] # Store last detections for skipped frames
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
                
            frame_count += 1
            
            if frame_count % FRAME_SKIP == 1:
                # Predict and track with YOLOv8 + ByteTrack (lower imgsz for speed)
                results = model.track(source=frame, classes=TARGET_CLASSES, persist=True, tracker="bytetrack.yaml", verbose=False, imgsz=320)
                
                # Extract tracked detections
                tracked_objects = []
                if results[0].boxes and results[0].boxes.id is not None:
                    boxes = results[0].boxes.xyxy.cpu().numpy()
                    track_ids = results[0].boxes.id.int().cpu().numpy()
                    confidences = results[0].boxes.conf.cpu().numpy()
                    class_ids = results[0].boxes.cls.int().cpu().numpy()
                    
                    for box, track_id, conf, cls_id in zip(boxes, track_ids, confidences, class_ids):
                        x1, y1, x2, y2 = box.tolist()
                        obj = {
                            "id": int(track_id),
                            "box": [x1, y1, x2, y2],
                            "class_id": int(cls_id),
                        }
                        tracked_objects.append(obj)
                        
                        total_confidence += float(conf)
                        total_detections += 1
    
                        # Update track history centroid
                        cx = int((x1 + x2) / 2)
                        cy = int((y1 + y2) / 2)
                        
                        if int(track_id) not in track_history:
                            track_history[int(track_id)] = []
                        track_history[int(track_id)].append((cx, cy))
                        
                        # Limit history length
                        if len(track_history[int(track_id)]) > 30:
                            track_history[int(track_id)].pop(0)
                            
                        # Check crossing logic
                        history = track_history[int(track_id)]
                        if len(history) >= 2 and int(track_id) not in counted_ids:
                            prev_point = history[-2]
                            curr_point = history[-1]
                            for l_start, l_end in custom_lines:
                                if intersect(l_start, l_end, prev_point, curr_point):
                                    counts[int(cls_id)] += 1
                                    counted_ids.add(int(track_id))
                                    break
                        
                        # Speed & Congestion Logic
                        if len(history) >= 10:
                            past_point = history[-10]
                            curr_point = history[-1]
                            dist_px = ((curr_point[0] - past_point[0])**2 + (curr_point[1] - past_point[1])**2)**0.5
                            
                            # Time for 10 updates
                            time_sec = (10.0 * FRAME_SKIP) / FPS
                            px_per_sec = dist_px / time_sec
                            
                            # Heuristic: 1 px/sec = 0.5 km/h
                            speed_kmh = round(px_per_sec * 0.5, 1)
                            track_speeds[int(track_id)] = speed_kmh
                            total_speeds.append(speed_kmh)
                            
                            # Stopped detection: if speed < 5 km/h
                            if speed_kmh < 5.0:
                                track_stopped_frames[int(track_id)] = track_stopped_frames.get(int(track_id), 0) + FRAME_SKIP
                            else:
                                track_stopped_frames[int(track_id)] = 0
                                
                            # If stopped for more than 2 seconds
                            if track_stopped_frames[int(track_id)] > (FPS * 2):
                                stopped_vehicle_ids.add(int(track_id))
            else:
                pass # Use previous frames 'tracked_objects', skip inference.
            
            # OpenCV Annotation Logic
            # Draw custom crossing lines
            for l_start, l_end in custom_lines:
                cv2.line(frame, l_start, l_end, (0, 0, 255), 3)
            
            for obj in tracked_objects:
                x1, y1, x2, y2 = map(int, obj["box"])
                t_id = obj["id"]
                cls_id = obj["class_id"]
                
                # Colors: Red if stopped, green if counted, yellow if not
                is_stopped = track_stopped_frames.get(t_id, 0) > (FPS * 2)
                
                if is_stopped:
                    color = (0, 0, 255) # Red in BGR
                elif t_id in counted_ids:
                    color = (0, 255, 0) # Green
                else:
                    color = (0, 255, 255) # Yellow
                
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                
                speed_str = f"{track_speeds.get(t_id, 0)} km/h"
                status_str = "STOPPED" if is_stopped else speed_str
                
                label = f"ID:{t_id} Cls:{cls_id} {status_str}"
                cv2.putText(frame, label, (x1, max(y1-10, 0)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                
            # Draw stats board
            cv2.putText(frame, f"Cars: {counts[2]} | Bikes: {counts[1]}", (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            cv2.putText(frame, f"Motorcycles: {counts[3]} | Trucks: {counts[7]}", (30, 90), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            
            # Convert BGR to RGB for imageio
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            out.append_data(frame_rgb)
            
            # Simulate a bit of processing delay for the test setup
            if frame_count % 30 == 0:
                print(f"[{job_id}] Processed {frame_count} frames. Cars counted: {counts[2]}")
                
        cap.release()
        out.close()
        
        avg_spd = sum(total_speeds) / len(total_speeds) if total_speeds else 0.0
        avg_acc = (total_confidence / total_detections) if total_detections > 0 else 0.0
        
        # Save Analytics Record
        job_record = db.query(models.ProcessingJob).filter(models.ProcessingJob.id == job_id).first()
        if job_record:
            analytics = db.query(models.Analytics).filter(models.Analytics.video_id == job_record.video_id).first()
            if analytics:
                analytics.car_count = counts[2]
                analytics.motorcycle_count = counts[3]
                analytics.bicycle_count = counts[1]
                analytics.bus_count = counts[5]
                analytics.truck_count = counts[7]
                analytics.person_count = counts[0]
                analytics.average_speed = avg_spd
                analytics.average_accuracy = avg_acc
                analytics.stopped_vehicles_count = len(stopped_vehicle_ids)
            else:
                analytics = models.Analytics(
                    video_id=job_record.video_id,
                    car_count=counts[2],
                    motorcycle_count=counts[3],
                    bicycle_count=counts[1],
                    bus_count=counts[5],
                    truck_count=counts[7],
                    person_count=counts[0],
                    average_speed=avg_spd,
                    average_accuracy=avg_acc,
                    stopped_vehicles_count=len(stopped_vehicle_ids)
                )
                db.add(analytics)
            db.commit()
        
        # Upload Processed Video to S3
        print(f"[{job_id}] Uploading processed video to MinIO...")
        processed_key = f"proc_{uuid.uuid4().hex[:8]}_{object_key}"
        s3_client.upload_file(out_filename, PROCESSED_BUCKET, processed_key)
        final_s3_url = f"s3://{PROCESSED_BUCKET}/{processed_key}"
        print(f"[{job_id}] Upload complete. URL: {final_s3_url}")
        
        # Cleanup local files
        os.remove(local_filename)
        os.remove(out_filename)
        
        print(f"[{job_id}] Finished processing. Total frames: {frame_count}")
        
        # Update Job and Video Records
        job_record = db.query(models.ProcessingJob).filter(models.ProcessingJob.id == job_id).first()
        if job_record:
            job_record.status = models.JobStatus.completed
            video_record = db.query(models.Video).filter(models.Video.id == job_record.video_id).first()
            if video_record:
                video_record.status = models.JobStatus.completed
                video_record.upload_path = final_s3_url # update pointing to processed file
        db.commit()
        
    except Exception as e:
        db.rollback()
        print(f"[{job_id}] Error: {str(e)}")
        update_job_status(db, job_id, models.JobStatus.failed)
    finally:
        # Cleanup DB session
        db.close()
