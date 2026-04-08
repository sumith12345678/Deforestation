import os
import cv2
import torch
import numpy as np
import torch.nn as nn
import torch.nn.functional as F
from torchvision.transforms import ToTensor, Resize
from PIL import Image
from skimage.measure import label, regionprops
from scipy import ndimage
import random
from torch.utils.data import Dataset, DataLoader

# UNet MODEL 

class DoubleConv(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(in_channels, out_channels, 3, padding=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_channels, out_channels, 3, padding=1),
            nn.ReLU(inplace=True)
        )

    def forward(self, x):
        return self.conv(x)


class UNet(nn.Module):
    def __init__(self):
        super().__init__()

        self.down1 = DoubleConv(3, 64)
        self.down2 = DoubleConv(64, 128)
        self.down3 = DoubleConv(128, 256)
        self.down4 = DoubleConv(256, 512)

        self.pool = nn.MaxPool2d(2)

        self.up1 = DoubleConv(512 + 256, 256)
        self.up2 = DoubleConv(256 + 128, 128)
        self.up3 = DoubleConv(128 + 64, 64)

        self.final = nn.Conv2d(64, 1, 1)

    def forward(self, x):

        c1 = self.down1(x)
        p1 = self.pool(c1)

        c2 = self.down2(p1)
        p2 = self.pool(c2)

        c3 = self.down3(p2)
        p3 = self.pool(c3)

        c4 = self.down4(p3)

        u1 = F.interpolate(c4, scale_factor=2, mode="bilinear")
        u1 = torch.cat([u1, c3], dim=1)
        u1 = self.up1(u1)

        u2 = F.interpolate(u1, scale_factor=2, mode="bilinear")
        u2 = torch.cat([u2, c2], dim=1)
        u2 = self.up2(u2)

        u3 = F.interpolate(u2, scale_factor=2, mode="bilinear")
        u3 = torch.cat([u3, c1], dim=1)
        u3 = self.up3(u3)

        return torch.sigmoid(self.final(u3))


# DATASET LOADER

class ForestDataset(Dataset):
    def __init__(self, img_dir, mask_dir):
        self.img_dir = img_dir
        self.mask_dir = mask_dir

        self.files = os.listdir(img_dir)

        self.resize = Resize((256, 256))
        self.to_tensor = ToTensor()

    def __len__(self):
        return len(self.files)

    def __getitem__(self, idx):
        img_name = self.files[idx]

        img_path = os.path.join(self.img_dir, img_name)

       
        base = os.path.splitext(img_name)[0]  # removes ONLY last .tiff
        mask_name = base + ".png"
        mask_path = os.path.join(self.mask_dir, mask_name)

        img = cv2.imread(img_path)
        mask = cv2.imread(mask_path, 0)

        if img is None:
            raise FileNotFoundError(f"IMAGE NOT FOUND: {img_path}")

        if mask is None:
            raise FileNotFoundError(f"MASK NOT FOUND: {mask_path}")

        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(img)
        img = np.array(self.resize(img))

        mask = Image.fromarray(mask)
        mask = np.array(self.resize(mask))

        img = self.to_tensor(img)
        mask = torch.tensor(mask / 255.0, dtype=torch.float32).unsqueeze(0)

        return img, mask


# TRAINING FUNCTION

def train_model():

    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    DATASET_PATH = os.path.join(BASE_DIR, "Amazon Forest Dataset/Training")

    TRAIN_IMG_DIR = os.path.join(DATASET_PATH, "images")
    TRAIN_MASK_DIR = os.path.join(DATASET_PATH, "masks")

    print("\nChecking dataset folders...")
    print(TRAIN_IMG_DIR)
    print(TRAIN_MASK_DIR)

    if not os.path.exists(TRAIN_IMG_DIR):
        print("ERROR: Training image directory NOT FOUND.")
        return

    if not os.path.exists(TRAIN_MASK_DIR):
        print("ERROR: Training mask directory NOT FOUND.")
        return

    dataset = ForestDataset(TRAIN_IMG_DIR, TRAIN_MASK_DIR)
    loader = DataLoader(dataset, batch_size=4, shuffle=True)

    model = UNet()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-4)
    loss_fn = nn.BCELoss()

    print("\n===== TRAINING STARTED =====\n")

    for epoch in range(5):
        for img, mask in loader:
            pred = model(img)
            loss = loss_fn(pred, mask)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

        print(f"[Epoch {epoch+1}/5] Loss = {loss.item():.4f}")

    torch.save(model.state_dict(), os.path.join(BASE_DIR, "model.pth"))
    print("\nModel saved as model.pth\n")

# MODEL UTILITIES

resize = Resize((256, 256))
to_tensor = ToTensor()

def load_model():
    base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    model_path = os.path.join(base, "model.pth")

    model = UNet()
    model.load_state_dict(torch.load(model_path, map_location="cpu"))
    model.eval()
    return model


def segment(model, img):
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img = np.array(resize(Image.fromarray(img)))
    img = to_tensor(img).unsqueeze(0)

    with torch.no_grad():
        mask = model(img)[0][0].numpy()

    return (mask > 0.5).astype(np.uint8)


# DISASTER PREDICTION (PATTERN-BASED)

def predict_disasters(before_mask, after_mask):

    lost = (before_mask == 1) & (after_mask == 0)
    lost_pixels = int(np.sum(lost))

    if lost_pixels == 0:
        return []

    labeled = label(lost)
    regions = regionprops(labeled)

    num_regions = len(regions)
    avg_area = np.mean([r.area for r in regions]) if regions else 0

    edge = ndimage.binary_dilation(lost) ^ lost
    edge_density = np.sum(edge) / max(lost_pixels, 1)

    loss_ratio = lost_pixels / lost.size

    disasters = []

    if edge_density > 1.3:
        disasters.append({
            "name": "Soil Erosion",
            "risk": "Medium",
            "definition": random.choice([
                "Vegetation loss exposes soil surfaces, increasing erosion risk.",
                "Forest removal weakens soil cohesion and increases sediment runoff.",
                "Loss of root structures accelerates topsoil displacement."
            ])
        })

    if num_regions > 10 and loss_ratio > 0.02:
        disasters.append({
            "name": "Flash Flood Risk",
            "risk": "Medium",
            "definition": random.choice([
                "Reduced vegetation limits water absorption and increases surface runoff.",
                "Fragmented forest cover intensifies rainwater accumulation.",
                "Loss of canopy increases flood susceptibility."
            ])
        })

    if avg_area > 600:
        disasters.append({
            "name": "Landslide Risk",
            "risk": "High",
            "definition": random.choice([
                "Large continuous deforestation weakens slope stability.",
                "Loss of deep-rooted trees reduces soil anchoring.",
                "Slope failure risk increases due to forest clearing."
            ])
        })

    if loss_ratio > 0.06:
        disasters.append({
            "name": "Land Degradation / Drought",
            "risk": "High",
            "definition": random.choice([
                "Vegetation loss disrupts moisture retention.",
                "Reduced evapotranspiration alters local climate balance.",
                "Soil fertility declines due to prolonged exposure."
            ])
        })

    return disasters


# MAIN DETECTION FUNCTION

def detect_deforestation(before_path, after_path):

    try:
        model = load_model()

        before = cv2.imread(before_path)
        after = cv2.imread(after_path)

        if before is None or after is None:
            raise ValueError("Invalid image input")

        before_mask = segment(model, before)
        after_mask = segment(model, after)

        diff = before_mask - after_mask

        lost_pixels = int(np.sum(diff == 1))
        total_pixels = int(diff.size)

        loss_percentage = round((lost_pixels / total_pixels) * 100, 2) if total_pixels else 0

        PIXEL_AREA_M2 = 100
        CARBON_PER_M2 = 14

        area_lost = lost_pixels * PIXEL_AREA_M2
        carbon_loss = area_lost * CARBON_PER_M2

        disasters = predict_disasters(before_mask, after_mask)

        return {
            "lost_pixels": lost_pixels,
            "total_pixels": total_pixels,
            "loss_percentage": loss_percentage,
            "area_lost": area_lost,
            "carbon_loss": carbon_loss,
            "disasters": disasters
        }

    except Exception as e:
        print("DEFORESTATION ERROR:", e)

        return {
            "lost_pixels": 0,
            "total_pixels": 0,
            "loss_percentage": 0,
            "area_lost": 0,
            "carbon_loss": 0,
            "disasters": []
        }
