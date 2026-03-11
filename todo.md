# AI Traffic Monitoring System — Engineering TODO Plan

## EPIC 1: Infrastructure & Project Setup
### Description
Provision the foundational cloud infrastructure, databases, object storage, and deployment orchestration required to support the AI Traffic Monitoring system.
### Goals
- Establish secure relational and object storage systems.
- Provision scalable Kubernetes orchestration.
- Set up background and message queuing services.
### Constraints
- Must use Docker containerization.
- Cloud environments must support GPU-enabled EC2 instances (e.g., G4).
### Dependencies (from PRD + Tech Stack)
- PRD Scope: Scalable architecture, secure file handling, logging, and monitoring.
- Tech Stack: PostgreSQL, AWS S3 / MinIO, Redis/RabbitMQ, Docker, Kubernetes, AWS.
### Related PRD Sections
- 4. Non-Functional Requirements
- 5. System Architecture Overview
- 6. Milestones (Phase 4)
### Related TechStack Sections
- 4. Database & Storage
- 5. Infrastructure & DevOps

### Features under this Epic

#### Feature 1.1 — Core Storage & Database Initialization
- Description: Provision and configure PostgreSQL and Object Storage (S3/MinIO).
- Functional Requirements: Must store application metadata, job states, user accounts, and serve uploaded/processed MP4 videos.
- Non-Functional Requirements: High availability, secure access credentials, automated backups.
- Inputs / Outputs: DB connection strings and S3 bucket credentials.
- Constraints: All data must be encrypted at rest and in transit.

##### Breakdown of this feature into step-by-step tasks:
1. Initialize new PostgreSQL instance or configure Docker Compose for local PostgreSQL development.
2. Initialize S3 bucket or MinIO instance with `raw-videos` and `processed-videos` buckets.
3. Configure IAM roles and policies for secure S3 bucket access.
4. Establish initial Alembic and SQLAlchemy configuration for database migrations in the backend directory.
5. Create foundational database schema structures (Users, Videos, ProcessingJobs tables).

##### Subtasks
- Configure connection pooling parameters for PostgreSQL.
- Add MinIO local setup in docker-compose.yml for dev parity.
- Document environment variable requirements for DB and S3 connections.

##### Dependencies
- None
##### Timeline Estimate
- 2 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- DevOps, Backend
##### Acceptance Criteria
Given the infrastructure is provisioned
When an internal service attempts to connect to the DB and S3 using environment credentials
Then the connections succeed and buckets/tables are accessible
##### Risks & Mitigation
- Risk: Development vs Production drift. Mitigation: Use Terraform or Helm charts for infrastructure as code.

#### Feature 1.2 — Message Broker Initialization
- Description: Set up Redis (and/or RabbitMQ) to handle background job queues for video processing.
- Functional Requirements: Must reliably manage task scheduling and status tracking.
- Non-Functional Requirements: Low message latency, fault tolerance.
- Inputs / Outputs: Queue connection URIs.
- Constraints: Must be strictly isolated from public internet access.

##### Breakdown of this feature into step-by-step tasks:
1. Deploy Redis container using Docker/Kubernetes.
2. Configure Redis persistence settings to prevent job loss on restart.
3. Setup basic Redis queue namespaces (e.g., `high-priority`, `video-processing`).
4. Write a test consumer script to verify message production and consumption.

##### Subtasks
- Secure Redis with a strong `requirepass` password.

##### Dependencies
- Feature 1.1 (Docker/K8s cluster availability)
##### Timeline Estimate
- 1 Day
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- DevOps
##### Acceptance Criteria
Given the Redis service is deployed
When a test producer pushes a message to the video-processing queue
Then a test consumer successfully reads and acknowledges the message
##### Risks & Mitigation
- Risk: Redis memory overflow on large queues. Mitigation: Monitor memory limits and implement strict DLQ (Dead Letter Queue) policies.

---

## EPIC 2: Backend API Services
### Description
Develop the core FastAPI backend to handle authentication, video uploads, background job orchestration, and analytics data retrieval.
### Goals
- Expose secure RESTful endpoints for the frontend.
- Handle multi-part MP4 uploads safely.
- Dispatch video processing tasks to the AI worker nodes.
### Constraints
- Must use Python and FastAPI.
- Must provide auto-generated Swagger API documentation.
- Must limit upload sizes and validate video formats.
### Dependencies (from PRD + Tech Stack)
- PRD Scope: MP4 video upload interface, per-class counting stats, JWT auth.
- Tech Stack: FastAPI, PostgreSQL, S3/MinIO, Redis+RQ / Celery+RabbitMQ.
### Related PRD Sections
- 3. Functional Requirements (Upload System, Outputs)
- 4. Non-Functional Requirements (Secure file handling)
### Related TechStack Sections
- 2. Backend

### Features under this Epic

#### Feature 2.1 — Authentication & Security System
- Description: Implement secure JWT-based authentication for user sessions.
- Functional Requirements: Users must be able to register, log in, and receive a JWT token. API endpoints must require this token.
- Non-Functional Requirements: Passwords must be hashed (e.g., bcrypt). Tokens must expire.
- Inputs / Outputs: Login credentials -> JWT token.
- Constraints: Token validation must add minimal latency to API calls.

##### Breakdown of this feature into step-by-step tasks:
1. Design and create User model in PostgreSQL with roles (admin, user).
2. Implement `/auth/register` and `/auth/login` FastAPI routes.
3. Integrate passlib for bcrypt password hashing.
4. Implement PyJWT for token generation and verification.
5. Create a `get_current_user` FastAPI dependency to protect routes.

##### Subtasks
- Add Swagger authorization configuration so API can be tested in browser.
- Write unit tests for token expiration and invalid token rejections.

##### Dependencies
- Feature 1.1 (Database setup)
##### Timeline Estimate
- 2 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- Backend
##### Acceptance Criteria
Given a user is not authenticated
When they attempt to access protected endpoints
Then the server returns 401 Unauthorized
##### Risks & Mitigation
- Risk: Token theft. Mitigation: Implement short-lived access tokens and refresh tokens.

#### Feature 2.2 — Secure Video Upload System
- Description: Endpoint to securely accept MP4 video uploads and store them in object storage.
- Functional Requirements: Accept multipart form uploads, validate file type (MP4), validate file size, generate upload session ID, and upload to S3/MinIO.
- Non-Functional Requirements: Scalable architecture for concurrent uploads.
- Inputs / Outputs: MP4 File -> Upload Session ID and storage URL.
- Constraints: Maximum file size must be configurable via environment variables.

##### Breakdown of this feature into step-by-step tasks:
1. Create `/upload` POST endpoint supporting `UploadFile` in FastAPI.
2. Implement file type validation middleware (must check MIME type and magic bytes for MP4).
3. Implement file size limit validation.
4. Integrate boto3/minio client to stream the uploaded file directly to the `raw-videos` S3 bucket.
5. Save a Video metadata record in PostgreSQL (status: Pending, upload_path, session_id).
6. Return the session/video ID to the frontend.

##### Subtasks
- Configure CORS to allow frontend applications to perform multipart form uploads.
- Implement error handling for broken connections during upload.

##### Dependencies
- Feature 2.1 (Auth), Feature 1.1 (S3 + DB)
##### Timeline Estimate
- 3 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- Backend
##### Acceptance Criteria
Given an authenticated user uploads an MP4 video within size limits
When the upload completely transfers
Then a unique session ID is returned and the file is present in the S3 bucket
##### Risks & Mitigation
- Risk: Memory exhaustion during upload. Mitigation: Stream directly to S3 chunk-by-chunk without loading the entire file into server RAM.

#### Feature 2.3 — Background Job Creation & Management
- Description: Enqueue processing jobs and monitor status.
- Functional Requirements: Trigger background processing once upload is complete. Allow frontend to poll or use WebSockets for job status.
- Non-Functional Requirements: Decoupled architecture.
- Inputs / Outputs: Video ID -> Job Status.
- Constraints: Must integrate with Redis/RQ or Celery.

##### Breakdown of this feature into step-by-step tasks:
1. Set up Redis Queue (RQ) or Celery worker configuration in the backend repo.
2. Update the `/upload` endpoint to push a task payload `{video_id, s3_path}` to the message queue after successful upload.
3. Create a `/jobs/{video_id}` GET endpoint to retrieve processing status (Pending, Processing, Completed, Failed).
4. Implement database updates in the worker base code to update job status stages.

##### Subtasks
- Create schemas for job status responses.
- Define retry logic for failed background jobs.

##### Dependencies
- Feature 2.2 (Upload), Feature 1.2 (Message Broker)
##### Timeline Estimate
- 2 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- Backend
##### Acceptance Criteria
Given a completed video upload
When the FastAPI server enqueues the job
Then a worker instance picks up the job and the job status transitions from Pending to Processing
##### Risks & Mitigation
- Risk: Ghost jobs if worker crashes. Mitigation: Implement job timeouts and automatic retry thresholds.

#### Feature 2.4 — Analytics & Reporting Endpoints
- Description: APIs to retrieve detection counts, lane breakdowns, and download statistical reports.
- Functional Requirements: Provide aggregated total counts per category, lane-specific counts, and generate CSV/JSON downloads.
- Non-Functional Requirements: Fast aggregation queries.
- Inputs / Outputs: Video ID -> JSON summary or CSV file download.
- Constraints: Must accurately reflect AI worker output.

##### Breakdown of this feature into step-by-step tasks:
1. Create `/analytics/{video_id}` endpoint returning JSON of total counts and per-lane breakdown.
2. Create `/analytics/{video_id}/csv` endpoint converting database aggregates to CSV format using Pandas or standard CSV module.
3. Ensure endpoints stream the processed video file securely from the `processed-videos` S3 bucket.

##### Subtasks
- Write DB queries to aggregate counts by class label (car, bus, etc.).
- Add endpoint unit tests.

##### Dependencies
- Feature 3.4 (AI worker must generate the data)
##### Timeline Estimate
- 2 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- Backend
##### Acceptance Criteria
Given a successfully processed video
When a user requests the CSV report
Then the server generates and streams a formatted CSV with correct per-class and per-lane data
##### Risks & Mitigation
- Risk: Slow queries on massive datasets. Mitigation: Pre-aggregate metadata during the AI processing phase rather than computing on read.

---

## EPIC 3: AI Processing Pipeline (Worker)
### Description
Develop the core AI worker node responsible for object detection, tracking, counting, and generating the final annotated video.
### Goals
- Achieve minimum 90% detection accuracy for traffic classes.
- Prevent double-counting through advanced object tracking.
- Effectively track lane-crossing logic.
### Constraints
- Must run in an isolated worker process (GPU optimized).
- Must utilize YOLOv8, ByteTrack (or DeepSORT), and OpenCV.
### Dependencies (from PRD + Tech Stack)
- PRD Scope: Object detection, tracking, line crossing, counting, annotated video output.
- Tech Stack: YOLOv8, ByteTrack, OpenCV, Python worker (Redis/Celery).
### Related PRD Sections
- 3. Functional Requirements (Processing Pipeline)
- 4. Non-Functional Requirements (Accuracy)
### Related TechStack Sections
- 1. AI & Computer Vision

### Features under this Epic

#### Feature 3.1 — Worker Preprocessing Pipeline
- Description: Worker service to pull jobs from Redis, download video from S3, and initialize frame extraction.
- Functional Requirements: Worker must extract MP4 frames iteratively with OpenCV without blowing up memory.
- Non-Functional Requirements: CPU/Memory efficiency.
- Inputs / Outputs: S3 URL -> Stream of Video Frames.
- Constraints: Frame processing must maintain original FPS.

##### Breakdown of this feature into step-by-step tasks:
1. Write worker entrypoint script using Celery/RQ to consume jobs from Redis.
2. Implement boto3 logic to download `raw-videos` file to worker temporary storage.
3. Write OpenCV `cv2.VideoCapture` generator to yield frames sequentially.
4. Establish basic Try/Catch wrapping to mark job as 'Failed' in DB on failure.

##### Subtasks
- Set up temporary space cleanup logic `os.remove` for downloaded videos.

##### Dependencies
- Feature 2.3 (Job orchestration)
##### Timeline Estimate
- 2 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- ML, Backend
##### Acceptance Criteria
Given a queued processing job
When the AI worker picks it up
Then the worker successfully downloads the video and extracts frames sequentially
##### Risks & Mitigation
- Risk: Large video filling up worker disk. Mitigation: Process videos in chunks or enforce strict storage TTLs.

#### Feature 3.2 — Object Detection Engine (YOLOv8)
- Description: Run YOLOv8 inference to detect (car, motorcycle, bicycle, bus, truck, person).
- Functional Requirements: Detect relevant bounding boxes with high confidence, filter out irrelevant COCO classes.
- Non-Functional Requirements: Min 90% accuracy, optimized GPU inference.
- Inputs / Outputs: Frame -> Bounding Boxes, Classes, Confidences.
- Constraints: Must use ONNX Runtime or TensorRT if available.

##### Breakdown of this feature into step-by-step tasks:
1. Integrate `ultralytics` YOLO model loader in the worker setup.
2. Apply filter for specific class IDs (car, motorcycle, bicycle, bus, truck, person).
3. Apply Non-Maximum Suppression (NMS) to eliminate overlapping boxes.
4. Export YOLO model to ONNX for optimized inference speed.

##### Subtasks
- Define standard bounding box format payload `[x1, y1, x2, y2, conf, cls]`.
- Store raw detection matrices in memory for the tracker.

##### Dependencies
- Feature 3.1 (Frame extractor)
##### Timeline Estimate
- 3 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- ML
##### Acceptance Criteria
Given a video frame containing vehicles and pedestrians
When the detection engine processes the frame
Then the output contains accurate bounding boxes and correct class labels > 90% of the time
##### Risks & Mitigation
- Risk: Low FPS during processing. Mitigation: Optimize batch sizes and ensure CUDA is configured.

#### Feature 3.3 — Multi-Object Tracking (ByteTrack)
- Description: Apply object tracking to assign persistent IDs to detected objects across frames to prevent double counting.
- Functional Requirements: Maintain identity of vehicles as they move through the frame or get temporarily occluded.
- Non-Functional Requirements: Low compute tracking overhead.
- Inputs / Outputs: YOLO Detections -> Tracked Objects (Bounding Box + ID).
- Constraints: Must be compatible with YOLO output logic.

##### Breakdown of this feature into step-by-step tasks:
1. Integrate ByteTrack or DeepSORT Python implementation into the worker pipeline.
2. Feed YOLO detections `(boxes, scores, classes)` into the tracker for every frame.
3. Maintain an active track registry containing recent object histories.
4. Handle ID switching and track termination (when object leaves the frame).

##### Subtasks
- Tune ByteTrack confidence thresholds `track_thresh` and `track_buffer`.

##### Dependencies
- Feature 3.2 (Object Detection)
##### Timeline Estimate
- 3 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- ML
##### Acceptance Criteria
Given consecutive video frames of a car moving
When processed by the tracking engine
Then the car retains the exact same ID number throughout its time in the frame
##### Risks & Mitigation
- Risk: ID switching due to occlusions (e.g., car behind a tree). Mitigation: Fine-tune the track buffer size allowing lost tracks to re-identify.

#### Feature 3.4 — Line-Crossing & Counting Logic
- Description: Count vehicles and mapping them per category and per lane using defined virtual lines.
- Functional Requirements: Accurately increment overall counts and lane-specific counts when object centroids cross predefined vectors.
- Non-Functional Requirements: Highly deterministic crossing logic.
- Inputs / Outputs: Track Histories -> Increment Database Counters.
- Constraints: Avoid double counting an ID that crosses, stops, and crosses again.

##### Breakdown of this feature into step-by-step tasks:
1. Define configurable virtual crossing lines (coordinates) for the video space.
2. Implement vector intersection algorithm or simple bounding-box center tracking logic vs the virtual line.
3. Validate when a tracked object `ID` completely crosses the line.
4. Maintain a set of `counted_ids` to ensure multiple crossings by the same object are ignored.
5. Save final aggregated statistics to the PostgreSQL database for the given Job ID.

##### Subtasks
- Implement multi-lane logic by defining separate line segments.
- Log per-class crossing events for debugging.

##### Dependencies
- Feature 3.3 (Tracking)
##### Timeline Estimate
- 4 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- ML
##### Acceptance Criteria
Given a tracked car crosses the defined counting line
When the line-crossing algorithm runs
Then the total car count is incremented strictly by 1, and the car's ID is marked as counted
##### Risks & Mitigation
- Risk: Diagonal crossings or varying camera angles break logic. Mitigation: Build a dynamic line configuration tool or utilize robust vector cross-product math to verify intersection direction.

#### Feature 3.5 — Annotated Video Generator
- Description: Draw bounding boxes, IDs, and live counts on frames, and compile into a processed MP4.
- Functional Requirements: Generate output video and upload to S3 `processed-videos` bucket.
- Non-Functional Requirements: Maintain visual clarity and smooth FPS.
- Inputs / Outputs: Original frames + Overlays -> Processed MP4 in S3.
- Constraints: Must use appropriate codecs (e.g., H.264).

##### Breakdown of this feature into step-by-step tasks:
1. Implement OpenCV drawing routines (`cv2.rectangle`, `cv2.putText`) to overlay bounding boxes, class labels, and tracking IDs on frames.
2. Overlay a dashboard graphic indicating the live count and lane lines.
3. Use OpenCV `VideoWriter` with `mp4v` or `avc1` codec to assemble processed frames into a new file.
4. Upload the final compiled video to S3 (`processed-videos`).
5. Update Database Job status to `Completed` with the new S3 URL.

##### Subtasks
- Set specific colors per object class for visual distinction.

##### Dependencies
- Feature 3.4
##### Timeline Estimate
- 2 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- ML
##### Acceptance Criteria
Given a completed tracking job
When the VideoWriter processes the frames
Then an annotated MP4 video with boxes and counts is correctly uploaded to S3
##### Risks & Mitigation
- Risk: Codec issues causing unplayable videos in browsers. Mitigation: Ensure the server uses H.264 (libx264 via ffmpeg wrapper if native OpenCV fails).

---

## EPIC 4: Frontend Web Application
### Description
Develop the React-based client interface using Next.js and Tailwind CSS for users to log in, upload videos, and view analytics.
### Goals
- Provide an intuitive upload interface with feedback.
- Display video analytics clearly in a unified dashboard.
### Constraints
- Must use Next.js, Tailwind CSS, and React Query or Zustand for state management.
### Dependencies (from PRD + Tech Stack)
- PRD Scope: Upload UI, Dashboard, Configurable limits, CSV/JSON downloads.
- Tech Stack: Next.js, React, Tailwind, Multipart upload.
### Related PRD Sections
- 3. Functional Requirements (Upload System)
- 5. System Architecture
### Related TechStack Sections
- 3. Frontend

### Features under this Epic

#### Feature 4.1 — Authentication UI & Global Layout
- Description: Design and implement the login, registration, and persistent dashboard layouts.
- Functional Requirements: Allow login/registration workflows. Protect dashboard routes requiring auth.
- Non-Functional Requirements: Highly responsive mobile-friendly design.
- Inputs / Outputs: User credentials -> Dashboard Access.
- Constraints: Secure storage of JWT.

##### Breakdown of this feature into step-by-step tasks:
1. Setup Next.js application scaffold with Tailwind CSS styling foundation.
2. Build Login and Registration forms with input validation using standard form libraries (React Hook Form).
3. Implement API integration to `/auth/login` to retrieve JWT.
4. Configure React context or Zustand to store JWT and user state securely.
5. Build the core Layout component including top navigation and sidebar.

##### Subtasks
- Add loading states to authentication buttons.
- Implement HTTP interceptors to attach the JWT to all outward API calls.

##### Dependencies
- Feature 2.1 (Backend Auth API)
##### Timeline Estimate
- 2 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- Frontend
##### Acceptance Criteria
Given an invalid username or password
When the user submits the login form
Then the UI displays an appropriate error message and prevents access
##### Risks & Mitigation
- Risk: XSS attacks stealing JWT from LocalStorage. Mitigation: Consider HttpOnly cookies or strictly sanitize any rendered user inputs.

#### Feature 4.2 — Drag-and-Drop Video Upload Interface
- Description: Create the primary interface for users to upload MP4 traffic videos.
- Functional Requirements: Client-side validation for MP4 and size. Visual upload progress bar.
- Non-Functional Requirements: Visual cues for drag-and-drop.
- Inputs / Outputs: Local File -> API multipart upload.
- Constraints: Provide clear UX for upload errors.

##### Breakdown of this feature into step-by-step tasks:
1. Create a drag-and-drop zone using standard HTML5 APIs or tools like `react-dropzone`.
2. Add client-side logic checking file `type === 'video/mp4'` and size.
3. Implement `XMLHttpRequest` or Axios implementation supporting `onUploadProgress` for accurate progress bars.
4. Render a progress bar tracking upload percentages.
5. On upload success, transition UI to a "Job Queued: Processing" state, utilizing React Query polling.

##### Subtasks
- Show visual previews or thumbnails if possible.
- Design failure state UI (e.g., "File too large").

##### Dependencies
- Feature 2.2, Feature 4.1
##### Timeline Estimate
- 3 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- Frontend
##### Acceptance Criteria
Given a user drops a valid MP4 file into the upload zone
When the upload commences
Then the progress bar actively updates until 100% and displays a success notification
##### Risks & Mitigation
- Risk: Browser crashing on very large file uploads. Mitigation: Implement chunked uploads in the frontend if required.

#### Feature 4.3 — Analytics Dashboard & Video Player
- Description: View processed video results alongside traffic statistics.
- Functional Requirements: Display the S3 annotated video via a standard web player. Render charts showing per-class counts and per-lane metrics.
- Non-Functional Requirements: Clean, accessible charting.
- Inputs / Outputs: Analytics API -> Bar Charts & Video.
- Constraints: Requires completed job datasets.

##### Breakdown of this feature into step-by-step tasks:
1. Implement the API integration using React Query to fetch `/analytics/{video_id}`.
2. Embed the native HTML5 `<video>` player pointing to the secure parsed S3 URL.
3. Integrate a charting library (e.g., Recharts or Chart.js) to build a Bar Chart for category counts (Cars, Bikes, etc.).
4. Build a dedicated section for "Per-Lane Breakdown" statistics.
5. Design an active polling mechanism to refresh the UI when job status changes from Processing to Complete.

##### Subtasks
- Style video controls using Tailwind.
- Apply skeleton loaders while React Query fetches data.

##### Dependencies
- Feature 2.4, Feature 3.5
##### Timeline Estimate
- 3 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- Frontend
##### Acceptance Criteria
Given a fully processed video exists
When the user navigates to the video dashboard
Then the annotated video is playable, and the total counts bar chart renders correctly
##### Risks & Mitigation
- Risk: Delayed video buffering. Mitigation: Ensure the `<video>` tag leverages `preload="metadata"`.

#### Feature 4.4 — Reports Download Implementation
- Description: Interface tools allowing users to download CSV or JSON metrics.
- Functional Requirements: Buttons triggering standard downloads of the analytics reports.
- Non-Functional Requirements: Fast response times.
- Inputs / Outputs: Button Click -> Download Trigger.
- Constraints: None.

##### Breakdown of this feature into step-by-step tasks:
1. Add "Download CSV" and "Download JSON" UI buttons to the Dashboard.
2. Wire the buttons to dispatch Blob blob/download requests to the backend `/analytics/{video_id}/csv` endpoints.
3. Handle browser `window.URL.createObjectURL(blob)` logic to force a clean file download.

##### Subtasks
- Apply loading spinners exclusively to the buttons while generating.

##### Dependencies
- Feature 4.3
##### Timeline Estimate
- 1 Day
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- Frontend
##### Acceptance Criteria
Given the user is on the analytics dashboard
When they click "Download CSV"
Then the browser downloads a properly formatted `.csv` file without errors
##### Risks & Mitigation
- Risk: Safari download behavior blocking. Mitigation: Trigger the download anchor tags correctly.

---

## EPIC 5: Deployment, Infrastructure & Optimization
### Description
Finalize production settings, scale the system, and deploy monitoring to strictly satisfy non-functional performance requirements.
### Goals
- Ensure YOLOv8 worker inferences are cost-effective and low-latency.
- Provision robust observability.
### Constraints
- Target AWS EC2 G4 (NVIDIA T4 GPUs) for worker nodes.
- Orchestration must run via Kubernetes.
### Dependencies (from PRD + Tech Stack)
- PRD Scope: Scalable architecture, Logging and monitoring.
- Tech Stack: K8s, Prometheus, Grafana, Sentry, Quantization, GPU.
### Related PRD Sections
- 4. Non-Functional Requirements
- 6. Milestones (Phase 4)
### Related TechStack Sections
- 5. Infrastructure & DevOps
- 6. Production Optimization

### Features under this Epic

#### Feature 5.1 — GPU Workload Orchestration
- Description: Configure Kubernetes to schedule AI worker pods exclusively on GPU nodes.
- Functional Requirements: Helm charts and manifests must utilize NVIDIA device plugins.
- Non-Functional Requirements: Maximum processing throughput.
- Inputs / Outputs: K8s Deployment -> Scheduled Pods.
- Constraints: Must not run AI logic on standard CPU nodes.

##### Breakdown of this feature into step-by-step tasks:
1. Ensure AWS EKS node groups contain G4dn instances.
2. Install nvidia-device-plugin within the Kubernetes cluster.
3. Update Worker deployment YAMLs adding `resources.limits.nvidia.com/gpu: 1`.
4. Configure Celery/RQ concurrency settings relative to VRAM limits to allow multiple processing jobs simultaneously if VRAM permits.

##### Subtasks
- Write deployment readiness probes.

##### Dependencies
- Feature 3.1
##### Timeline Estimate
- 2 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- DevOps
##### Acceptance Criteria
Given a heavily loaded system with multiple uploads
When checking the Kubernetes pods
Then multiple worker instances are seamlessly scheduled and utilizing GPU resources automatically
##### Risks & Mitigation
- Risk: OOM errors on GPU. Mitigation: Implement strict memory limits within the YOLO inference pipeline.

#### Feature 5.2 — AI Inference Optimization
- Description: Apply Quantization and TensorRT scaling to the YOLO pipeline.
- Functional Requirements: Speeds up frame processing times.
- Non-Functional Requirements: Reduce inference cost without dropping accuracy below 90%.
- Inputs / Outputs: YOLO weights -> Engine weights.
- Constraints: specific to NVIDIA architectures.

##### Breakdown of this feature into step-by-step tasks:
1. Convert YOLOv8 PT weights to ONNX format.
2. Use NVIDIA TensorRT to apply FP16 (or INT8) quantization.
3. Update the Python AI Worker code to use `TensorRTExecutionProvider` with the ONNX runtime.
4. Benchmark tracking metrics post-quantization to verify >90% accuracy is preserved.

##### Subtasks
- Cache TensorRT engine files to speed up worker cold starts.

##### Dependencies
- Feature 3.2
##### Timeline Estimate
- 3 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- ML
##### Acceptance Criteria
Given the AI worker is deployed to production
When processing a video using quantized models
Then the processing time is significantly reduced compared to standard PyTorch weights, while accuracy remains >= 90%
##### Risks & Mitigation
- Risk: Significant accuracy degradation. Mitigation: Stick to FP16 quantization instead of INT8 if accuracy drops too far.

#### Feature 5.3 — Logging & Observability (Prometheus/Grafana/Sentry)
- Description: Configure end-to-end metrics tracking and error reporting.
- Functional Requirements: Real-time graphs covering upload rates, processing latency, and system errors.
- Non-Functional Requirements: 99.9% visibility into system defects.
- Inputs / Outputs: Application Telemetry -> Grafana Dashboards.
- Constraints: Must collect metrics across Frontend, Backend API, and Worker Nodes.

##### Breakdown of this feature into step-by-step tasks:
1. Connect Sentry DSNs inside FastAPI, Next.js, and the AI Worker codebase to capture uncaught exceptions globally.
2. Expose a `/metrics` Prometheus endpoint in the FastAPI backend via `prometheus-fastapi-instrumentator`.
3. Install Prometheus and Grafana onto the cluster via Helm.
4. Build a core Grafana dashboard visualizing HTTP Request Rates, Processing Queue Length, and GPU usage.

##### Subtasks
- Configure Slack alerts on critical backend crash conditions via Sentry.

##### Dependencies
- Epic 1, Epic 2, Epic 3, Epic 4
##### Timeline Estimate
- 3 Days
##### Engineering Role (Frontend, Backend, ML, DevOps, QA)
- DevOps
##### Acceptance Criteria
Given the system is running
When a pipeline crashes or times out
Then Sentry instantly captures the full stack trace and Prometheus visualizes internal backend server stress
##### Risks & Mitigation
- Risk: Metrics cluttering storage. Mitigation: Set proper retention rules in Prometheus (e.g., 15 days max storage).

---

## EPIC 6: Phase 2 - Advanced Analytics & Interactive UI
### Description
Introduce advanced capabilities to the AI Traffic Monitoring System, including interactive user-defined counting zones, speed estimation, congestion detection, and a comprehensive video history dashboard.
### Goals
- Allow users to draw custom counting lines and polygons dynamically.
- Calculate and display approximate vehicle speeds (mph/kmh).
- Detect and highlight stopped vehicles or traffic jams.
- Provide a persistent history of all uploaded and processed videos per user.
### Constraints
- Zone drawing must handle coordinate scaling between the UI video player and the backend processing frame resolution.
- Speed estimation requires calibration or heuristic approximations (e.g., assuming average lane widths or camera perspectives).

### Features under this Epic

#### Feature 6.1 — Video History Dashboard
- Description: A new dashboard page or section displaying a grid/list of past uploaded videos and their processing statuses.
- Functional Requirements: Fetch user's videos from DB, display thumbnails or generic icons, show status, and allow clicking to view the full analytics page.
- Non-Functional Requirements: Pagination or lazy loading for users with many videos.

#### Feature 6.2 — Interactive Zone & Line Drawing UI
- Description: A frontend tool allowing users to draw custom lines or polygons on a preview frame of their uploaded video before starting the processing job.
- Functional Requirements: Extract a preview frame, overlay a canvas, let users draw lines/polygons, and send the coordinates to the backend config.
- Non-Functional Requirements: Responsive canvas scaling.

#### Feature 6.3 — Multi-Line / Multi-Zone Processing Engine
- Description: Update the AI worker to accept custom drawn coordinates and count vehicles entering/exiting those specific zones or crossing specific lines.
- Functional Requirements: Replace the dynamic 70% line with the user-provided coordinates. Handle multiple independent lines/zones.

#### Feature 6.4 — Speed Estimation & Congestion Detection
- Description: Calculate approximate vehicle speed based on distance traveled over time (using bounding box centroids) and identify stationary vehicles.
- Functional Requirements: Track historical positions, apply perspective heuristics to estimate real-world distance, calculate speed, and trigger "Stopped" tags if a vehicle doesn't move for X seconds. Overlay speed and status on the annotated video.
