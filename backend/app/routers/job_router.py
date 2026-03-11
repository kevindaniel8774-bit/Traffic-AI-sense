from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import boto3
from app import models, schemas, database, auth

s3_client = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    aws_access_key_id="minioadmin",
    aws_secret_access_key="minioadminpassword"
)

router = APIRouter(prefix="/jobs", tags=["Jobs"])

@router.get("/{video_id}")
def get_job_status(
    video_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    video = db.query(models.Video).filter(models.Video.id == video_id, models.Video.owner_id == current_user.id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found or access denied.")
        
    job = db.query(models.ProcessingJob).filter(models.ProcessingJob.video_id == video_id).order_by(models.ProcessingJob.created_at.desc()).first()
    if not job:
        raise HTTPException(status_code=404, detail="No processing jobs found for this video.")
        
    video_url = None
    if video.upload_path and video.upload_path.startswith("s3://"):
        try:
            # Parse s3://bucket/key
            path_parts = video.upload_path.replace("s3://", "").split("/", 1)
            bucket = path_parts[0]
            key = path_parts[1]
            video_url = s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': bucket, 'Key': key},
                ExpiresIn=3600
            )
        except Exception as e:
            # Fallback for UI if presign fails
            video_url = video.upload_path.replace("s3://", "http://localhost:9000/")
        
    return {
        "job_id": job.id,
        "video_id": job.video_id,
        "status": job.status,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
        "video_url": video_url
    }
