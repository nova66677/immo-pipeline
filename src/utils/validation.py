import pandas as pd


def qc_basic(df: pd.DataFrame):
    checks = {
        "prix>0": (df["prix"] > 0).mean(),
        "surface>9": (df["surface"] > 9).mean(),
        "prix_m2 plausible": ((df["prix_m2"] > 500) & (df["prix_m2"] < 30000)).mean(),
    }
    return checks
