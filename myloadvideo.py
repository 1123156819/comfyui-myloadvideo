import os
import torch
import numpy as np
from PIL import Image

import folder_paths
import cv2

class MyLoadVideo:
    @classmethod
    def INPUT_TYPES(cls):
        # 从ComfyUI的输入目录读取视频文件列表
        input_dir = folder_paths.get_input_directory()
        files = [f for f in os.listdir(input_dir) if os.path.isfile(os.path.join(input_dir, f)) and f.lower().endswith(('.mp4', '.avi', '.mov', '.mkv', '.gif'))]
        return {
            "required": {
                "video": (sorted(files), {"video_upload": True}),
                "skip_first_frames": ("INT", {"default": 0, "min": 0, "max": 999999, "step": 1}),
                "frame_load_cap": ("INT", {"default": 171, "min": 1, "max": 999999, "step": 1}),
            }
        }

    # 节点功能描述
    RETURN_TYPES = ("IMAGE", "INT",)
    RETURN_NAMES = ("IMAGES", "frame_count",)
    FUNCTION = "load_video"
    CATEGORY = "image/video"
    
    # 防止缓存的关键：只有当视频文件或参数改变时，节点才会重新执行
    @classmethod
    def IS_CHANGED(cls, video, skip_first_frames, frame_load_cap):
        video_path = folder_paths.get_annotated_filepath(video)
        mtime = os.path.getmtime(video_path)
        return (mtime, skip_first_frames, frame_load_cap)

    def load_video(self, video, skip_first_frames, frame_load_cap):
        # 1. 获取视频文件的完整路径
        video_path = folder_paths.get_annotated_filepath(video)
        
        # 2. 使用OpenCV打开视频
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise Exception(f"Could not open video file: {video_path}")
        
        frames = []
        current_frame_index = 0
        
        # 3. 跳过开头部分
        if skip_first_frames > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, skip_first_frames)
            current_frame_index = skip_first_frames
        
        # 4. 逐帧读取，直到达到容量或视频结束
        total_frames_to_read = frame_load_cap
        frames_read = 0
        
        while frames_read < total_frames_to_read:
            ret, frame = cap.read()
            if not ret:
                break
            
            # OpenCV读取的是BGR格式，需要转换为ComfyUI需要的RGB格式
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            # 转换为PIL Image，再转为torch tensor
            pil_img = Image.fromarray(frame_rgb)
            img_tensor = torch.from_numpy(np.array(pil_img).astype(np.float32) / 255.0)
            frames.append(img_tensor)
            
            frames_read += 1
        
        # 5. 释放视频资源
        cap.release()
        
        if len(frames) == 0:
            raise Exception("No frames were read from the video.")
        
        # 6. 将帧列表堆叠成一个批次张量
        images = torch.stack(frames, dim=0)
        
        return (images, len(images),)
    
# 节点映射
NODE_CLASS_MAPPINGS = {
    "MyLoadVideo": MyLoadVideo,
    "MySplitImageBatch": MySplitImageBatch,
    "MyDropLastFrames": MyDropLastFrames,
}

# 节点显示名称映射（可选）
NODE_DISPLAY_NAME_MAPPINGS = {
    "MyLoadVideo": "My Load Video",
    "MySplitImageBatch": "My Split Image Batch",
    "MyDropLastFrames": "My Drop Last Frames",
}


class MySplitImageBatch:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "start_index": ("INT", {"default": 0, "min": 0, "max": 999999, "step": 1, "display": "Start Frame"}),
                "length": ("INT", {"default": 100, "min": 1, "max": 999999, "step": 1, "display": "Length"}),
            },
            "optional": {
                "select_every_nth": ("INT", {"default": 1, "min": 1, "max": 999, "step": 1, "display": "Every Nth Frame"}),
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
                "drop_last_n": ("INT", {"default": 5, "min": 0, "max": 999999, "step": 1, "display": "Drop Last N Frames"}),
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
        
