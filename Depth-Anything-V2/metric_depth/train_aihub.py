import os
import torch

from torch.utils.data import DataLoader
from torch.optim import AdamW

from dataset.aihub import AIHubDepth
from depth_anything_v2.dpt import DepthAnythingV2
from util.loss import SiLogLoss


# --------------------------------------------------
# 설정
# --------------------------------------------------

DEVICE = (
    "cuda"
    if torch.cuda.is_available()
    else "mps"
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
    else "cpu"
)

EPOCHS = 5
BATCH_SIZE = 1
LR = 5e-6
MAX_DEPTH = 80.0

CHECKPOINT = (
    "runs_aihub/"
    "depth_anything_v2_aihub_vits.pth"
)

SAVE_DIR = "runs_aihub"
SAVE_PATH = os.path.join(
    SAVE_DIR,
    "depth_anything_v2_aihub_vits.pth"
)

os.makedirs(SAVE_DIR, exist_ok=True)


# --------------------------------------------------
# Dataset
# --------------------------------------------------

trainset = AIHubDepth(
    root="aihub_dataset",
    mode="train",
    size=(518, 518),
)

trainloader = DataLoader(
    trainset,
    batch_size=BATCH_SIZE,
    shuffle=True,
    num_workers=0,
)


# --------------------------------------------------
# Model
# --------------------------------------------------

model_configs = {
    "vits": {
        "encoder": "vits",
        "features": 64,
        "out_channels": [48, 96, 192, 384],
    }
}

model = DepthAnythingV2(
    **{
        **model_configs["vits"],
        "max_depth": MAX_DEPTH,
    }
)

print("Pretrained checkpoint loading...")

state_dict = torch.load(
    CHECKPOINT,
    map_location="cpu",
)

model.load_state_dict(
    state_dict,
    strict=True,
)

model = model.to(DEVICE)

print("Device:", DEVICE)
print("Train samples:", len(trainset))


# --------------------------------------------------
# Loss / Optimizer
# --------------------------------------------------

criterion = SiLogLoss().to(DEVICE)

optimizer = AdamW(
    [
        {
            "params": [
                param
                for name, param
                in model.named_parameters()
                if "pretrained" in name
            ],
            "lr": LR,
        },
        {
            "params": [
                param
                for name, param
                in model.named_parameters()
                if "pretrained" not in name
            ],
            "lr": LR * 10,
        },
    ],
    betas=(0.9, 0.999),
    weight_decay=0.01,
)


# --------------------------------------------------
# Training
# --------------------------------------------------

print()
print("=" * 60)
print("AI Hub Depth Anything V2 Fine-tuning 시작")
print("=" * 60)

best_loss = float("inf")

for epoch in range(EPOCHS):

    model.train()

    total_loss = 0.0

    print(
        f"\nEpoch {epoch + 1}/{EPOCHS}"
    )

    for step, sample in enumerate(trainloader):

        image = sample["image"].to(
            DEVICE
        ).float()

        depth = sample["depth"].to(
            DEVICE
        ).float()

        valid_mask = sample[
            "valid_mask"
        ].to(DEVICE)

        optimizer.zero_grad()

        pred = model(image)

        mask = (
            valid_mask
            & (depth > 0)
            & (depth <= MAX_DEPTH)
        )

        loss = criterion(
            pred,
            depth,
            mask,
        )

        loss.backward()

        optimizer.step()

        total_loss += loss.item()

        print(
            f"  step {step + 1}/{len(trainloader)}"
            f" | loss: {loss.item():.4f}"
        )

    avg_loss = (
        total_loss
        / len(trainloader)
    )

    print(
        f"Epoch {epoch + 1}"
        f" 평균 loss: {avg_loss:.4f}"
    )

    if avg_loss < best_loss:

        best_loss = avg_loss

        torch.save(
            model.state_dict(),
            SAVE_PATH,
        )

        print(
            "★ best model 저장:",
            SAVE_PATH
        )


print()
print("=" * 60)
print("Fine-tuning 완료")
print("Best loss:", best_loss)
print("저장 위치:", SAVE_PATH)
print("=" * 60)