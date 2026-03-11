import traceback
from app.worker import process_video
from app.database import get_db
from app.models import ProcessingJob

# override cv2.VideoCapture to stop after 10 frames? No, just patch the function.
with open('app/worker.py', 'r') as f:
    code = f.read()

code = code.replace('frame_count += 1', 'frame_count += 1\n            if frame_count > 10: raise ValueError(\"STOP\")')

with open('debug_worker.py', 'w') as f:
    f.write(code)
