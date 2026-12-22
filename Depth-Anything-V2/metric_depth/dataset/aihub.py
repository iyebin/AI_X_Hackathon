from pathlib import Path

import cv2
import numpy as np
import torch

from torch.utils.data import Dataset
from torchvision.transforms import Compose

from dataset.transform import Resize, NormalizeImage, PrepareForNet, Crop


class AIHubDepth(Dataset):

    def __init__(
        self,
        root="aihub_dataset",
        mode="train",
        size=(518, 518),
        focal_px=1399.32,
        baseline_m=0.120062,
        disparity_scale=16.0,
    ):
        self.mode = mode
        self.size = size

        self.root = Path(root)

        self.image_dir = self.root / "images" / mode
        self.disp_dir = self.root / "disp16" / mode
        self.conf_dir = self.root / "confidence" / mode

        self.focal_px = focal_px
        self.baseline_m = baseline_m
        self.disparity_scale = disparity_scale

        self.images = sorted(self.image_dir.glob("*.png"))

        if len(self.images) == 0:
            raise RuntimeError(
                f"이미지를 찾을 수 없습니다: {self.image_dir.resolve()}"
            )

        net_w, net_h = size

        self.transform = Compose([
            Resize(
                width=net_w,
                height=net_h,
                resize_target=True,
                keep_aspect_ratio=True,
                ensure_multiple_of=14,
                resize_method="lower_bound",
                image_interpolation_method=cv2.INTER_CUBIC,
            ),

            NormalizeImage(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            ),

            PrepareForNet(),

        ] + ([Crop(size[0])] if mode == "train" else []))

    def __getitem__(self, index):

        image_path = self.images[index]
        name = image_path.stem

        disp_path = self.disp_dir / f"{name}.png"
        conf_path = self.conf_dir / f"{name}.png"

        if not disp_path.exists():
            raise FileNotFoundError(
                f"disp16 없음: {disp_path}"
            )

        if not conf_path.exists():
            raise FileNotFoundError(
                f"confidence 없음: {conf_path}"
            )

        # RGB 이미지
        image = cv2.imread(str(image_path))

        if image is None:
            raise RuntimeError(
                f"이미지 읽기 실패: {image_path}"
            )

        image = cv2.cvtColor(
            image,
            cv2.COLOR_BGR2RGB
        )

        image = image.astype(
            np.float32
        ) / 255.0

        # 16-bit disparity
        disp_raw = cv2.imread(
            str(disp_path),
            cv2.IMREAD_UNCHANGED
        )

        if disp_raw is None:
            raise RuntimeError(
                f"disp16 읽기 실패: {disp_path}"
            )

        disp_raw = disp_raw.astype(
            np.float32
        )

        disparity = (
            disp_raw /
            self.disparity_scale
        )

        # disparity -> metric depth
        depth = np.zeros_like(
            disparity,
            dtype=np.float32
        )

        valid_disp = disparity > 0

        depth[valid_disp] = (
            self.focal_px
            * self.baseline_m
            / disparity[valid_disp]
        )

        # confidence mask
        confidence = cv2.imread(
            str(conf_path),
            cv2.IMREAD_UNCHANGED
        )

        if confidence is None:
            raise RuntimeError(
                f"confidence 읽기 실패: {conf_path}"
            )

        if confidence.ndim == 3:
            confidence = confidence[:, :, 0]

        valid_mask = (
            (confidence > 0)
            & valid_disp
        )

        valid_mask = (
            valid_mask
            & np.isfinite(depth)
            & (depth > 0)
            & (depth <= 80.0)
        )

        depth[~valid_mask] = 0.0

        # Transform
        # 공식 Resize는 "depth"와 "mask" 키를 같이 resize함
        sample = self.transform({
            "image": image,
            "depth": depth,
            "mask": valid_mask.astype(np.float32),
        })

        sample["image"] = torch.from_numpy(
            sample["image"]
        ).float()

        sample["depth"] = torch.from_numpy(
            sample["depth"]
        ).float()

        sample["valid_mask"] = torch.from_numpy(
            sample["mask"]
        ).bool()

        del sample["mask"]

        sample["image_path"] = str(
            image_path
        )

        return sample

    def __len__(self):
        return len(self.images)