# Traffic AI Sense

![Traffic AI Sense](https://github.com/kevindaniel8774-bit/Traffic-AI-sense)

Traffic AI Sense is a web-based AI system that accepts MP4 video uploads and performs vehicle and pedestrian monitoring. The system uses advanced object detection and tracking to count cars, bikes, and pedestrians, providing processed annotated video outputs and downloadable analytics (JSON/CSV).

## Features

- **MP4 Video Upload:** Upload your traffic footage through a modern web interface.
- **AI-Based Detection:** Object detection for cars, motorcycles, bicycles, buses, trucks, and people.
- **Multi-Object Tracking:** Prevents double counting and enables accurate line-crossing logic.
- **Analytics & Reports:** Provides total counts per category, per-lane breakdowns, and downloadable reports.
- **Processed Video Output:** View and download annotated video output with bounding boxes and trajectory tracking.

## Architecture

The project is structured with a Microservices architecture:
- **Frontend:** Next.js application for uploading videos and viewing the analytics dashboard.
- **Backend API:** FastAPI application handling job management, uploads, and data aggregation.
- **AI Worker:** Python-based worker using YOLOv8 for detection, tracking, and processing the videos.
- **Database / Cache:** PostgreSQL and Redis for storing metadata, managing queues, and caching results.
- **Deployment:** Contains Docker Compose and Kubernetes deployment configurations (`k8s/`).

## Project Structure

```bash
.
├── backend/            # FastAPI Backend and AI Worker
├── frontend/           # Next.js Frontend UI
├── k8s/                # Kubernetes Deployment Manifests
├── docker-compose.yml  # Docker Compose for local development
└── ...
```

## Getting Started

### Local Development (Docker)

1. Clone the repository:
   ```bash
   git clone https://github.com/kevindaniel8774-bit/Traffic-AI-sense.git
   cd Traffic-AI-sense
   ```

2. Start the services using Docker Compose:
   ```bash
   docker-compose up -d --build
   ```

3. Access the frontend dashboard at `http://localhost:3000` and the API at `http://localhost:8000`.

### Local Development (Manual)

To run the application manually, you need to set up the backend and frontend separately:
- **Backend:** Navigate to `backend/`, install requirements, and run `uvicorn app.main:app --reload`.
- **Worker:** From `backend/`, run `python worker.py` to start the Redis consumer/AI task processor.
- **Frontend:** Navigate to `frontend/`, run `npm install`, and then `npm run dev`.

## License

This project is open-source.
