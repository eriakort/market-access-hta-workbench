"""
Markov Model Skeleton (Python / NumPy)
Teaching template — expand with your own data
"""

import numpy as np
import pandas as pd

# ----- Parameters -----
cycles = 10
discount_rate = 0.035

# Transition matrix (rows sum to 1): Healthy, Sick, Dead
trans = np.array([
    [0.85, 0.10, 0.05],  # from Healthy
    [0.05, 0.70, 0.25],  # from Sick
    [0.00, 0.00, 1.00],  # from Dead
])

util = np.array([0.90, 0.60, 0.00])
cost = np.array([200, 1500, 0])

# ----- Cohort simulation -----
state = np.array([1.0, 0.0, 0.0])
rows = []
for t in range(cycles + 1):
    qaly = state @ util
    c = state @ cost
    rows.append({"cycle": t, "qaly": qaly, "cost": c})
    state = state @ trans

results = pd.DataFrame(rows)
results["qaly_disc"] = results["qaly"] / (1 + discount_rate) ** results["cycle"]
results["cost_disc"] = results["cost"] / (1 + discount_rate) ** results["cycle"]

total_qaly = results["qaly_disc"].sum()
total_cost = results["cost_disc"].sum()
print(f"Total discounted QALYs: {total_qaly:.3f}")
print(f"Total discounted cost: {total_cost:.0f}")

# ----- Next steps -----
# 1. Replace transitions with trial-derived values
# 2. Add a second strategy and compute ICER
# 3. Wrap in a function and run PSA with np.random
# 4. Plot CEAC with plotly or matplotlib
