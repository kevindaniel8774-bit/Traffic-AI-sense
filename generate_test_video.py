import cv2
import numpy as np

print("Generating test video...")
out = cv2.VideoWriter("test_video.mp4", cv2.VideoWriter_fourcc(*'mp4v'), 30, (1920, 1080))

for i in range(30):
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    # Add some text to make sure we know it's our test video
    cv2.putText(frame, "TRAFFIC TEST", (500, 500), cv2.FONT_HERSHEY_SIMPLEX, 3, (255, 255, 255), 5)
    out.write(frame)

out.release()
print("Success - test_video.mp4 created")
