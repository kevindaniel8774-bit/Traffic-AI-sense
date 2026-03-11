from fastapi import APIRouter, File, UploadFile, Depends, HTTPException, status, Body
from sqlalchemy.orm import Session
import os
import uuid
import boto3
from botocore.exceptions import ClientError
from app import models, schemas, database, auth
from app.worker_queue import video_queue

router = APIRouter(prefix="/videos", tags=["Videos"])

s3_client = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    aws_access_key_id="minioadmin",
    aws_secret_access_key="minioadminpassword"
)

BUCKET_NAME = "raw-videos"

@router.post("/upload")
def upload_video(
    file: UploadFile = File(...),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    if file.content_type != "video/mp4":
        raise HTTPException(status_code=400, detail="Only MP4 files are supported.")
    
    session_id = str(uuid.uuid4())
    filename = f"{session_id}_{file.filename}"
    
    # Upload to S3 (MinIO)
    try:
        s3_client.upload_fileobj(file.file, BUCKET_NAME, filename)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"S3 Upload failed: {str(e)}")

    # Create Database Record
    new_video = models.Video(
        filename=file.filename,
        upload_path=f"s3://{BUCKET_NAME}/{filename}",
        session_id=session_id,
        owner_id=current_user.id
    )
    
    db.add(new_video)
    db.commit()
    db.refresh(new_video)
    
    # Push to Redis queue
    new_job = models.ProcessingJob(video_id=new_video.id)
    db.add(new_job)
    db.commit()
    db.refresh(new_job)
    
    # Note: Job is NOT enqueued here anymore. Decoupled to allow user to draw lines.
    
    return {"message": "Video uploaded successfully. Ready for setup.", "session_id": session_id, "video_id": new_video.id, "job_id": new_job.id}

@router.get("/{video_id}/raw_url")
def get_raw_video_url(
    video_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    video = db.query(models.Video).filter(models.Video.id == video_id, models.Video.owner_id == current_user.id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
        
    try:
        url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': BUCKET_NAME, 'Key': video.filename},
            ExpiresIn=3600
        )
        return {"url": url}
    except ClientError as e:
        raise HTTPException(status_code=500, detail=f"Could not generate URL: {str(e)}")

@router.post("/{video_id}/process")
def start_processing(
    video_id: int,
    config: dict = Body(...),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    video = db.query(models.Video).filter(models.Video.id == video_id, models.Video.owner_id == current_user.id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
        
    job = db.query(models.ProcessingJob).filter(models.ProcessingJob.video_id == video.id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    if job.status not in [models.JobStatus.pending, models.JobStatus.failed]:
        raise HTTPException(status_code=400, detail=f"Cannot process job in {job.status} state")
        
    job.config = config
    db.commit()
    
    # Enqueue background processing with a 1-hour timeout for large videos
    video_queue.enqueue("app.worker.process_video", job.id, video.upload_path, job_timeout=3600)
    
    return {"message": "Processing started", "job_id": job.id}

@router.get("/history")
def get_video_history(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    videos = db.query(models.Video).filter(models.Video.owner_id == current_user.id).order_by(models.Video.created_at.desc()).offset(skip).limit(limit).all()
    
    result = []
    for video in videos:
        # Get the latest job status
        latest_job = db.query(models.ProcessingJob).filter(models.ProcessingJob.video_id == video.id).order_by(models.ProcessingJob.created_at.desc()).first()
        status = latest_job.status if latest_job else video.status
        job_id = latest_job.id if latest_job else None
        
        result.append({
            "id": video.id,
            "filename": video.filename,
            "status": status,
            "created_at": video.created_at,
            "job_id": job_id
        })
        
    return result
