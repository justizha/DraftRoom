from dataclasses import asdict

import pandas as pd
import plotly.express as px

from .models import HeroRank


def meta_scatter(heroes: list[HeroRank], min_pick: float = 0.0):
    df = pd.DataFrame([asdict(h) for h in heroes])
    df = df[df["pick"] >= min_pick]
    fig = px.scatter(
        df,
        x="pick",
        y="win",
        size="ban",
        color="ban",
        hover_name="name",
        color_continuous_scale="Turbo",
        labels={"pick": "Pick rate (%)", "win": "Win rate (%)", "ban": "Ban rate (%)"},
        title="MLBB hero meta: pick rate vs win rate (bubble = ban rate)",
    )
    fig.add_hline(y=50, line_dash="dash", line_color="gray")
    return fig