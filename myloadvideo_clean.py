import os
import torch
import numpy as np
from PIL import Image

import folder_paths
import cv2


class MyLoadVideo:
    @classmethod
    def INPUT_TYPES(cls):
        input_dir = folder_paths.get_input_directory()
        files = [f for f in os.listdir(input_dir) if os.path.isfile(os.path.join(input_dir, f)) and f.lower().endswith(('.mp4', '.avi', '.mov', '.mkv', '.gif'))]
        return {
            "required": {
                "video": (sorted(files), {"video_upload": True}),
                "skip_first_frames": ("INT", {"default": 0, "min": 0, "max": 999999, "step": 1}),
                "frame_load_cap": ("INT", {"default": 171, "min": 1, "max": 999999, "step": 1}),
            }
        }

    RETURN_TYPES = ("IMAGE", "INT",)
    RETURN_NAMES = ("IMAGES", "frame_count",)
    FUNCTION = "load_video"
    CATEGORY = "image/video"

    @classmethod
    def IS_CHANGED(cls, video, skip_first_frames, frame_load_cap):
        video_path = folder_paths.get_annotated_filepath(video)
        mtime = os.path.getmtime(video_path)
        return (mtime, skip_first_frames, frame_load_cap)

    def load_video(self, video, skip_first_frames, frame_load_cap):
        video_path = folder_paths.get_annotated_filepath(video)
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise Exception(f"Could not open video file: {video_path}")

        frames = []
        current_frame_index = 0

        if skip_first_frames > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, skip_first_frames)
            current_frame_index = skip_first_frames

        total_frames_to_read = frame_load_cap
        frames_read = 0

        while frames_read < total_frames_to_read:
            ret, frame = cap.read()
            if not ret:
                break

            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(frame_rgb)
            img_tensor = torch.from_numpy(np.array(pil_img).astype(np.float32) / 255.0)
            frames.append(img_tensor)
            frames_read += 1

        cap.release()

        if len(frames) == 0:
            raise Exception("No frames were read from the video.")

        images = torch.stack(frames, dim=0)
        return (images, len(images),)


class MySplitImageBatch:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "start_index": ("INT", {"default": 0, "min": 0, "max": 999999, "step": 1}),
                "length": ("INT", {"default": 100, "min": 1, "max": 999999, "step": 1}),
            },
            "optional": {
                "select_every_nth": ("INT", {"default": 1, "min": 1, "max": 999, "step": 1}),
            }
        }

    RETURN_TYPES = ("IMAGE", "INT",)
    RETURN_NAMES = ("IMAGES", "frame_count",)
    FUNCTION = "split_images"
    CATEGORY = "image/video"

    @classmethod
    def IS_CHANGED(cls, images, start_index, length, select_every_nth=1):
        return len(images)

    def split_images(self, images, start_index, length, select_every_nth=1):
        total_frames = len(images)

        if select_every_nth > 1:
            indices = list(range(start_index, min(start_index + length * select_every_nth, total_frames), select_every_nth))
            selected_images = images[indices]
        else:
            end_index = min(start_index + length, total_frames)
            selected_images = images[start_index:end_index]

        if len(selected_images) == 0:
            raise ValueError(f"No frames selected. Total frames: {total_frames}, start: {start_index}, length: {length}")

        return (selected_images, len(selected_images),)


class MyDropLastFrames:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "drop_last_n": ("INT", {"default": 5, "min": 0, "max": 999999, "step": 1}),
            }
        }

    RETURN_TYPES = ("IMAGE", "INT",)
    RETURN_NAMES = ("IMAGES", "frame_count",)
    FUNCTION = "drop_last_frames"
    CATEGORY = "image/video"

    @classmethod
    def IS_CHANGED(cls, images, drop_last_n):
        return len(images)

    def drop_last_frames(self, images, drop_last_n):
        total_frames = len(images)

        if drop_last_n <= 0:
            return (images, total_frames)

        if drop_last_n >= total_frames:
            raise ValueError(f"Cannot drop {drop_last_n} frames from only {total_frames} frames")

        selected_images = images[:-drop_last_n]
        return (selected_images, len(selected_images),)


NODE_CLASS_MAPPINGS = {
    "MyLoadVideo": MyLoadVideo,
    "MySplitImageBatch": MySplitImageBatch,
    "MyDropLastFrames": MyDropLastFrames,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "MyLoadVideo": "My Load Video",
    "MySplitImageBatch": "My Split Image Batch",
    "MyDropLastFrames": "My Drop Last Frames",
}
