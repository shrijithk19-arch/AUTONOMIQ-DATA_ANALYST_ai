from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
count = 500
regions = rng.choice(["North", "South", "East", "West"], count)
categories = rng.choice(["Electronics", "Home", "Apparel", "Sports"], count)
revenue = rng.normal(150, 35, count) * (1 + np.where(regions == "West", 0.18, 0))
cost = revenue * rng.uniform(0.58, 0.82, count)
discount = rng.uniform(0, 25, count)
orders = rng.poisson(8, count) + 1
frame = pd.DataFrame({
    "order_id": range(1001, 1001 + count),
    "date": pd.date_range("2025-01-01", periods=count, freq="D"),
    "customer_id": rng.integers(1, 180, count),
    "region": regions,
    "category": categories,
    "revenue": revenue.round(2),
    "cost": cost.round(2),
    "profit": (revenue - cost).round(2),
    "discount_pct": discount.round(2),
    "orders": orders,
})
frame.loc[rng.choice(frame.index, 8, replace=False), "revenue"] = rng.normal(900, 80, 8).round(2)
output = Path(__file__).parent
(output / "ecommerce").mkdir(parents=True, exist_ok=True)
frame.to_csv(output / "ecommerce" / "ecommerce_demo.csv", index=False)
print(output / "ecommerce" / "ecommerce_demo.csv")
