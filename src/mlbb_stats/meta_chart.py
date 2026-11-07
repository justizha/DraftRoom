import httpx
import pandas as pd
import plotly.express as px

BASE = "https://arena.rone.dev"

r = httpx.get(BASE + "/api/heroes/rank", timeout=30)
r.raise_for_status()
records = r.json()["data"]["records"]

rows = []
for rec in records:
    d = rec["data"]
    rows.append({
        "hero": d["main_hero"]["data"].get("name", f"id {d['main_heroid']}"),
        "pick_rate": d["main_hero_appearance_rate"] * 100,
        "win_rate": d["main_hero_win_rate"] * 100,
        "ban_rate": d["main_hero_ban_rate"] * 100,
    })

df = pd.DataFrame(rows)
print(len(df), "heroes")
print(df.sort_values("win_rate", ascending=False).head(10))

fig = px.scatter(
    df,
    x="pick_rate",
    y="win_rate",
    size="ban_rate",
    color="ban_rate",
    hover_name="hero",
    color_continuous_scale="Turbo",
    labels={
        "pick_rate": "Pick rate (%)",
        "win_rate": "Win rate (%)",
        "ban_rate": "Ban rate (%)",
    },
    title="MLBB hero meta: pick rate vs win rate (bubble = ban rate)",
)
fig.add_hline(y=50, line_dash="dash", line_color="gray")
fig.write_html("hero_meta.html", auto_open=True)