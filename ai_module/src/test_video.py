
import cv2
import os

# Path of our Rope Mallakhamb video
video_path = "D:\\mca\\SEM3_RESEARCH_PROJECT\\ai_module\\data\\rope\\rope_test_01.mp4"

# Check whether the video file exists
if not os.path.exists(video_path):
    print("ERROR: Video file not found!")
else:
    print("Video file found successfully!")

    # Open the video
    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():
        print("ERROR: Could not open the video!")
    else:
        print("Video opened successfully!")

        # Get video information
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        duration = total_frames / fps if fps > 0 else 0

        print("Total Frames:", total_frames)
        print("FPS:", fps)
        print("Video Width:", width)
        print("Video Height:", height)
        print("Duration:", round(duration, 2), "seconds")

    cap.release()
