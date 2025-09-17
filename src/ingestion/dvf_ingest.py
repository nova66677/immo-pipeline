import os
import unicodedata
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv

load_dotenv()
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
RAW = DATA_DIR / "raw" / "dvf"
INTERIM = DATA_DIR / "interim"
INTERIM.mkdir(parents=True, exist_ok=True)


def norm(s: str) -> str:
    """Normalise un nom de colonne: minuscules, retire accents, espaces -> _."""
    s = s.strip().lower()
    s = "".join(
        ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch)
    )
    s = s.replace(" ", "_")
    s = s.replace("__", "_")
    return s


# Mapping depuis DVF brut (français) -> noms internes
# (après normalisation ci-dessus)
COLMAP = {
    "identifiant_de_document": "doc_id",
    "reference_document": "ref_doc",
    "date_mutation": "date",
    "nature_mutation": "nature",
    "valeur_fonciere": "prix",
    "code_postal": "cp",
    "commune": "commune",
    "code_departement": "code_departement",
    "code_commune": "insee_commune",
    "type_local": "type_local",
    "code_type_local": "code_type_local",
    "surface_reelle_bati": "surface",
    "nombre_pieces_principales": "pieces",
    "surface_terrain": "surface_terrain",
    # coords absentes du DVF brut — resteront NaN pour l’instant
    # "longitude": "lon",
    # "latitude": "lat",
    # "annee_construction": "annee",  # non présent partout
}

# Colonnes minimales nécessaires à la suite
MIN_INTERNAL = [
    "date",
    "nature",
    "prix",
    "type_local",
    "surface",
    "pieces",
    "cp",
    "commune",
    "insee_commune",
]


def read_dvf_file(p: Path) -> pd.DataFrame:
    if p.suffix == ".parquet":
        return pd.read_parquet(p)
    if p.suffix == ".csv":
        return pd.read_csv(p, sep="|", dtype=str, low_memory=False)
    if p.suffix == ".txt":
        return pd.read_csv(p, sep="|", dtype=str, low_memory=False)
    if p.suffix == ".gz" and p.name.endswith(".txt.gz"):
        return pd.read_csv(p, sep="|", compression="gzip", dtype=str, low_memory=False)
    raise ValueError(f"Unsupported file: {p}")


def coerce_num(s: pd.Series) -> pd.Series:
    """Convertit nombres DVF: enlève espaces, remplace virgules par points, to_numeric."""
    s = s.astype(str).str.replace("\u00A0", " ", regex=False)
    s = s.str.replace(" ", "", regex=False)  # supprime séparateurs de milliers
    s = s.str.replace(",", ".", regex=False)  # virgule décimale -> point
    return pd.to_numeric(s, errors="coerce")


def run(dept: str | None = None):
    files = sorted(
        [p for p in RAW.glob("*.*") if p.suffix in (".parquet", ".csv", ".txt", ".gz")]
    )
    assert files, f"Aucun fichier DVF trouvé dans {RAW}"

    parts = []
    for f in files:
        df = read_dvf_file(f)

        # Normalise header
        df.columns = [norm(c) for c in df.columns]

        # Conserve + renomme ce qu'on connaît
        present = [c for c in COLMAP.keys() if c in df.columns]
        if not present:
            raise ValueError(
                f"Aucune colonne attendue trouvée dans {f}. Colonnes vues: {df.columns.tolist()[:10]} ..."
            )

        df = df[present].rename(columns={c: COLMAP[c] for c in present})

        # Types & parsing
        if "prix" in df.columns:
            df["prix"] = coerce_num(df["prix"])
        if "surface" in df.columns:
            df["surface"] = coerce_num(df["surface"])
        if "pieces" in df.columns:
            df["pieces"] = pd.to_numeric(df["pieces"], errors="coerce")
        if "surface_terrain" in df.columns:
            df["surface_terrain"] = coerce_num(df["surface_terrain"])

        # Date
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"], errors="coerce", format="mixed")

        # Codes
        for c in ("cp", "insee_commune", "code_departement"):
            if c in df.columns:
                df[c] = df[c].astype(str).str.strip()

        parts.append(df)

    dvf = pd.concat(parts, ignore_index=True)

    # Filtrage minimal
    keep = ["prix", "surface"]
    for k in keep:
        if k not in dvf.columns:
            raise ValueError(
                f"Colonne manquante après mapping: {k}. Colonnes: {dvf.columns.tolist()}"
            )

    # Si département demandé (ex: 29), filtre par code département OU code postal
    if dept:
        dept = str(dept).zfill(2)
        mask = False
        if "code_departement" in dvf.columns:
            mask = dvf["code_departement"].str.startswith(dept, na=False)
        if not isinstance(mask, pd.Series) or mask.sum() == 0:
            if "cp" in dvf.columns:
                mask = dvf["cp"].str.startswith(dept, na=False)
        dvf = dvf[mask] if isinstance(mask, pd.Series) else dvf

    # Nettoyage et dérivées
    dvf = dvf.dropna(subset=["prix", "surface"]).copy()
    dvf = dvf[(dvf["prix"] > 0) & (dvf["surface"] > 9)]
    dvf["prix_m2"] = dvf["prix"] / dvf["surface"]

    # Colonnes minimales assurées (création si absentes)
    for c in MIN_INTERNAL:
        if c not in dvf.columns:
            dvf[c] = pd.NA

    # Placeholder pour coords (inconnues dans DVF brut)
    for c in ("lat", "lon"):
        if c not in dvf.columns:
            dvf[c] = pd.NA

    out = INTERIM / f"dvf_clean_{dept or 'FR'}.parquet"
    dvf.to_parquet(out, index=False)
    print(f"Saved: {out}, rows={len(dvf)}, cols={len(dvf.columns)}")


if __name__ == "__main__":
    dept = os.getenv("DEPT_PILOT", None)
    run(dept)
