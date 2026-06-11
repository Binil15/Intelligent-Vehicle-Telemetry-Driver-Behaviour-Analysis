import pandas as pd
from sklearn.ensemble import RandomForestClassifier
import joblib
import os

os.makedirs("models", exist_ok=True)

DATA_PATH = "data/training_data.csv"
MODEL_PATH = "models/driving_model.pkl"

# Load dataset
df = pd.read_csv(DATA_PATH)

print("Original data shape:", df.shape)

# Clean dataset
df = df.replace([float("inf"), float("-inf")], None)
df = df.dropna()

print("After cleaning:", df.shape)

# Features
X = df[[
    "speed",
    "rpm",
    "throttle_pos",
    "acceleration",
    "delta_throttle",
    "braking_intensity",
    "cornering_force"
]]

y = df["label"]

# Train model
model = RandomForestClassifier(
    n_estimators=120,
    max_depth=12,
    random_state=42
)

model.fit(X, y)

# Save model
joblib.dump(model, MODEL_PATH)

print("✅ Model trained and saved:", MODEL_PATH)