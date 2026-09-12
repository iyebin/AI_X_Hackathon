from dataset.aihub import AIHubDepth


dataset = AIHubDepth(
    root="aihub_dataset",
    mode="train",
    size=(518, 518),
)

print("데이터 수:", len(dataset))

sample = dataset[0]

print("image:", sample["image"].shape)
print("depth:", sample["depth"].shape)
print("valid_mask:", sample["valid_mask"].shape)

valid = sample["valid_mask"]

print("유효 픽셀 수:", valid.sum().item())

if valid.sum() > 0:
    depth = sample["depth"][valid]

    print("depth min:", depth.min().item())
    print("depth max:", depth.max().item())
    print("depth mean:", depth.mean().item())

print("Loader 테스트 성공!")