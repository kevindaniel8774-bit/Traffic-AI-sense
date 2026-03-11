from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from app import models, database, auth
import csv
import io

router = APIRouter(prefix="/analytics", tags=["Analytics"])

@router.get("/{video_id}")
def get_analytics(
    video_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    video = db.query(models.Video).filter(models.Video.id == video_id, models.Video.owner_id == current_user.id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found or access denied")
        
    stats = db.query(models.Analytics).filter(models.Analytics.video_id == video_id).first()
    if not stats:
        # If the job isn't done or AI hasn't written the records, we return empty structure.
        return {
            "video_id": video_id,
            "status": "Pending/No Data",
            "counts": {}
        }
        
    return {
        "video_id": video_id,
        "counts": {
            "car": stats.car_count,
            "motorcycle": stats.motorcycle_count,
            "bicycle": stats.bicycle_count,
            "bus": stats.bus_count,
            "truck": stats.truck_count,
            "person": stats.person_count
        },
        "average_speed": stats.average_speed,
        "average_accuracy": stats.average_accuracy,
        "stopped_vehicles_count": stats.stopped_vehicles_count
    }

@router.get("/{video_id}/csv")
def download_analytics_csv(
    video_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    video = db.query(models.Video).filter(models.Video.id == video_id, models.Video.owner_id == current_user.id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found or access denied")
        
    stats = db.query(models.Analytics).filter(models.Analytics.video_id == video_id).first()
    if not stats:
        raise HTTPException(status_code=400, detail="Analytics not available for this video yet")
        
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Category", "Total Count"])
    writer.writerow(["Car", stats.car_count])
    writer.writerow(["Motorcycle", stats.motorcycle_count])
    writer.writerow(["Bicycle", stats.bicycle_count])
    writer.writerow(["Bus", stats.bus_count])
    writer.writerow(["Truck", stats.truck_count])
    writer.writerow(["Person", stats.person_count])
    writer.writerow(["Average Speed (km/h)", stats.average_speed])
    writer.writerow(["Stopped Vehicles", stats.stopped_vehicles_count])
    
    response = Response(content=output.getvalue(), media_type="text/csv")
    response.headers["Content-Disposition"] = f"attachment; filename=video_{video_id}_analytics.csv"
    return response
