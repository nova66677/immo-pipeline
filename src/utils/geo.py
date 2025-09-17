import h3
import pandas as pd


def to_h3(df: pd.DataFrame, res: int, lat_col="lat", lon_col="lon", out="h3"):
    assert (
        lat_col in df and lon_col in df
    ), "lat/lon nécessaires (géocodés S2 si absents)"
    df[out] = [
        h3.geo_to_h3(lat, lon, res) for lat, lon in zip(df[lat_col], df[lon_col])
    ]
    return df


def ring(h3_id: str, k: int):
    return list(h3.k_ring(h3_id, k))
