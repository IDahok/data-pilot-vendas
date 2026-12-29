"""Leitura do original, tratamento em memória e persistência no padrão brasileiro."""

from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
ORIGINAL = RAIZ / "sales.csv"
TRATADO = RAIZ / "data" / "processed" / "sales_clean.csv"
COLUNAS = (
    "pedido_id",
    "data",
    "produto",
    "categoria",
    "cliente_id",
    "cidade",
    "canal",
    "quantidade",
    "preco_unitario",
    "status",
)
DINHEIRO = ("preco_unitario", "receita")


def ler_original() -> pd.DataFrame:
    # Ler o texto antes de converter evita confundir registros na deduplicação.
    return pd.read_csv(ORIGINAL, encoding="utf-8-sig", dtype=str, keep_default_na=False)


def preparar(bruto: pd.DataFrame) -> pd.DataFrame:
    if set(bruto.columns) != set(COLUNAS):
        raise ValueError("Confira as colunas do sales.csv no README.")
    if bruto.empty:
        raise ValueError("O sales.csv está vazio.")
    df = bruto.drop_duplicates().copy()
    for coluna in COLUNAS:
        df[coluna] = df[coluna].str.strip()
        if df[coluna].isna().any() or df[coluna].eq("").any():
            raise ValueError(f"Há campos vazios em {coluna}.")

    df["status"] = df["status"].str.casefold().replace("concluído", "concluido")
    if not df["status"].isin(["concluido", "cancelado"]).all():
        raise ValueError("Há status diferentes de concluído e cancelado.")
    if df.groupby("pedido_id")["status"].nunique().gt(1).any():
        raise ValueError("Um mesmo pedido apresenta status conflitantes.")

    df["data"] = pd.to_datetime(df["data"], format="%Y-%m-%d", errors="coerce")
    if df["data"].isna().any():
        raise ValueError("Há datas inválidas. Use o formato AAAA-MM-DD.")
    df["mes"] = df["data"].dt.to_period("M").astype(str)
    if not df["quantidade"].str.fullmatch(r"[1-9][0-9]*").all():
        raise ValueError("A quantidade deve ser um inteiro positivo.")
    df["quantidade"] = df["quantidade"].astype("int64")
    if not df["preco_unitario"].str.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?").all():
        raise ValueError("Confira os preços. Use ponto e até duas casas decimais.")
    df["preco_unitario"] = df["preco_unitario"].map(Decimal)
    df["receita"] = df["preco_unitario"] * df["quantidade"]
    return df.reset_index(drop=True)


def csv_brasileiro(df: pd.DataFrame) -> bytes:
    saida = df.copy()
    # O parâmetro decimal do Pandas só formata automaticamente os floats.
    for coluna in DINHEIRO:
        saida[coluna] = saida[coluna].map(lambda valor: f"{valor:.2f}".replace(".", ","))
    return saida.to_csv(
        index=False, sep=";", decimal=",", date_format="%Y-%m-%d", lineterminator="\n"
    ).encode("utf-8-sig")


def ler_tratado() -> pd.DataFrame:
    base = pd.read_csv(
        TRATADO,
        sep=";",
        decimal=",",
        encoding="utf-8-sig",
        keep_default_na=False,
        dtype=str,
    )
    base["data"] = pd.to_datetime(base["data"], format="%Y-%m-%d")
    base["quantidade"] = base["quantidade"].astype("int64")
    for coluna in DINHEIRO:
        base[coluna] = base[coluna].str.replace(",", ".", regex=False).map(Decimal)
    return base


def processar(bruto: pd.DataFrame) -> pd.DataFrame:
    conteudo = csv_brasileiro(preparar(bruto))
    if not TRATADO.exists() or TRATADO.read_bytes() != conteudo:
        TRATADO.parent.mkdir(parents=True, exist_ok=True)
        # Troca atômica para outra sessão não ler um arquivo incompleto.
        with NamedTemporaryFile(dir=TRATADO.parent, delete=False) as temporario:
            temporario.write(conteudo)
        Path(temporario.name).replace(TRATADO)
    return ler_tratado()


def diagnostico() -> None:
    bruto = ler_original()
    print(bruto.head().to_string(index=False))
    print(f"\nOriginal: {len(bruto)} linhas, {len(bruto.columns)} colunas")
    print("Duplicatas exatas:", bruto.duplicated().sum())
    print("Status originais:\n", bruto["status"].value_counts().to_string())
    base = processar(bruto)
    print("\nTipos após tratamento:\n", base.dtypes.to_string())
    print(f"Período: {base.data.min():%d/%m/%Y} a {base.data.max():%d/%m/%Y}")
    print("Pedidos distintos:", base["pedido_id"].nunique())
    print(base.groupby("status")["pedido_id"].nunique().to_string())
    print(f"Arquivo tratado: {TRATADO.relative_to(RAIZ)} ({len(base)} registros)")


if __name__ == "__main__":
    diagnostico()
