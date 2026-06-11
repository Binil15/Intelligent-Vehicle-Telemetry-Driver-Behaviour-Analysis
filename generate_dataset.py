import pandas as pd
import random
import os

OUTPUT = "data/training_data.csv"
os.makedirs("data", exist_ok=True)

SAMPLES_PER_CLASS = 5000

dataset = []

def noise(x, scale=0.1):
    return x * (1 + random.uniform(-scale, scale))

def rand(a, b):
    return random.uniform(a, b)

# ────────────────
# SMOOTH
# ────────────────
for _ in range(SAMPLES_PER_CLASS):
    speed = rand(20, 70)
    rpm = rand(1200, 2800)
    throttle = rand(10, 40)
    acc = rand(-1.5, 1.5)
    d_throttle = rand(-8, 8)
    brake = rand(0, 30)
    corner = rand(0, 0.8)

    dataset.append([
        noise(speed), noise(rpm), noise(throttle),
        noise(acc), noise(d_throttle),
        noise(brake), noise(corner),
        "Smooth"
    ])

# ────────────────
# NORMAL
# ────────────────
for _ in range(SAMPLES_PER_CLASS):
    speed = rand(30, 90)
    rpm = rand(1500, 3500)
    throttle = rand(20, 60)
    acc = rand(-2.5, 2.5)
    d_throttle = rand(-15, 15)
    brake = rand(10, 50)
    corner = rand(0.3, 1.2)

    dataset.append([
        noise(speed), noise(rpm), noise(throttle),
        noise(acc), noise(d_throttle),
        noise(brake), noise(corner),
        "Normal"
    ])

# ────────────────
# AGGRESSIVE
# ────────────────
for _ in range(SAMPLES_PER_CLASS):
    speed = rand(40, 110)
    rpm = rand(2500, 5000)
    throttle = rand(40, 85)
    acc = rand(-3.5, 3.5)
    d_throttle = rand(-25, 25)
    brake = rand(30, 80)
    corner = rand(0.8, 2.2)

    dataset.append([
        noise(speed), noise(rpm), noise(throttle),
        noise(acc), noise(d_throttle),
        noise(brake), noise(corner),
        "Aggressive"
    ])

# ────────────────
# RASH
# ────────────────
for _ in range(SAMPLES_PER_CLASS):
    speed = rand(50, 120)
    rpm = rand(3000, 6500)
    throttle = rand(60, 100)
    acc = rand(-5, 5)
    d_throttle = rand(-40, 40)
    brake = rand(60, 100)
    corner = rand(1.5, 3.0)

    dataset.append([
        noise(speed), noise(rpm), noise(throttle),
        noise(acc), noise(d_throttle),
        noise(brake), noise(corner),
        "Rash"
    ])

# ────────────────
# ADD MISLABEL NOISE (CRITICAL)
# ────────────────
for i in range(len(dataset)):
    if random.random() < 0.08:  # 8% label noise
        dataset[i][-1] = random.choice(["Smooth", "Normal", "Aggressive", "Rash"])


# ────────────────
# SAVE
# ────────────────
df = pd.DataFrame(dataset, columns=[
    "speed",
    "rpm",
    "throttle_pos",
    "acceleration",
    "delta_throttle",
    "braking_intensity",
    "cornering_force",
    "label"
])

df = df.sample(frac=1).reset_index(drop=True)

df.to_csv(OUTPUT, index=False)

print("✅ TRAINING dataset created:", OUTPUT)
print(df["label"].value_counts())