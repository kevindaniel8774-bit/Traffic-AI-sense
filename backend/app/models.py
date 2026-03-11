from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum, JSON, Float
from sqlalchemy.orm import relationship
import enum
from datetime import datetime
from .database import Base

# (Existing models omitted for brevity, adding the analytics model)

class UserRole(str, enum.Enum):
    admin = "admin"
    user = "user"

class JobStatus(str, enum.Enum):
    pending = "Pending"
    processing = "Processing"
    completed = "Completed"
    failed = "Failed"

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(Enum(UserRole), default=UserRole.user)
    videos = relationship("Video", back_populates="owner")

class Video(Base):
    __tablename__ = "videos"
    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    upload_path = Column(String, nullable=False)
    session_id = Column(String, unique=True, index=True)
    status = Column(Enum(JobStatus), default=JobStatus.pending)
    owner_id = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    owner = relationship("User", back_populates="videos")
    jobs = relationship("ProcessingJob", back_populates="video")
    analytics = relationship("Analytics", back_populates="video", uselist=False)

class ProcessingJob(Base):
    __tablename__ = "processing_jobs"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"))
    status = Column(Enum(JobStatus), default=JobStatus.pending)
    config = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    video = relationship("Video", back_populates="jobs")

class Analytics(Base):
    __tablename__ = "analytics"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"), unique=True)
    car_count = Column(Integer, default=0)
    motorcycle_count = Column(Integer, default=0)
    bicycle_count = Column(Integer, default=0)
    bus_count = Column(Integer, default=0)
    truck_count = Column(Integer, default=0)
    person_count = Column(Integer, default=0)
    average_speed = Column(Float, default=0.0)
    average_accuracy = Column(Float, default=0.0)
    stopped_vehicles_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    video = relationship("Video", back_populates="analytics")
