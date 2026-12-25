"""O que a API-Football não tem de 2018 e 2022, tirado da StatsBomb Open Data.

- xg_statsbomb.parquet: gols esperados (xG) por time e jogo; na API, só a partir de 2026.
- funcoes_statsbomb.parquet: a função de cada jogador; em 2018 o desenho tático da API não traz a posição real.
As duas fontes se ligam por seleção e número da camisa. Usa os eventos já limpos do projeto statsbomb-analise
(pasta na variável de ambiente STATSBOMB_PROJETO).
"""
import os
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
SB = Path(os.environ.get("STATSBOMB_PROJETO", RAIZ.parent / "StatsBomb_Open_Data")) / "dados"
COPAS = {2018: 3, 2022: 106}                                  # temporada na StatsBomb (competição 43 = Copa do Mundo)

partes = []
for copa, s in COPAS.items():
    e = pd.read_parquet(SB / "consumo" / "eventos" / f"43_{s}.parquet",
                        columns=["match_id", "period", "team_name", "type_name", "shot_type_name", "shot_statsbomb_xg"])
    e = e[(e.type_name == "Shot") & (e.period < 5)].assign(team_name=lambda d: d.team_name.astype(str))
    e["sem"] = e.shot_statsbomb_xg.where(e.shot_type_name != "Penalty", 0)
    x = e.groupby(["match_id", "team_name"]).agg(xg=("shot_statsbomb_xg", "sum"), xg_sem_penalti=("sem", "sum")).reset_index()
    p = pd.read_parquet(SB / "limpos" / "partidas.parquet", columns=["match_id", "competition_id", "season_id", "match_date", "home_team_name", "away_team_name"])
    p = p[(p.competition_id == 43) & (p.season_id == s)]
    lados = pd.concat([p.rename(columns={"home_team_name": "time", "away_team_name": "adversario"}),
                       p.rename(columns={"away_team_name": "time", "home_team_name": "adversario"})])
    lados[["time", "adversario"]] = lados[["time", "adversario"]].astype(str)
    x = lados.merge(x, left_on=["match_id", "time"], right_on=["match_id", "team_name"], how="left").fillna({"xg": 0, "xg_sem_penalti": 0})
    # Bélgica x Inglaterra (2018) e Croácia x Marrocos (2022) jogaram duas vezes: "encontro" diz se é o 1º ou o 2º
    x["encontro"] = x.sort_values("match_date").groupby(["time", "adversario"]).cumcount() + 1
    partes.append(x.assign(copa=copa)[["copa", "encontro", "time", "adversario", "xg", "xg_sem_penalti"]])
r = pd.concat(partes, ignore_index=True).replace({"United States": "USA"})
r["copa"], r["encontro"] = r.copa.astype("int16"), r.encontro.astype("int8")
r[["xg", "xg_sem_penalti"]] = r[["xg", "xg_sem_penalti"]].astype("float32")
r.to_parquet(RAIZ / "dados" / "tratados" / "xg_statsbomb.parquet", compression="zstd", compression_level=19, index=False)

# ---------------------------------------------------------------------------------------------------- função dos jogadores
def funcao(p: str) -> str:
    if p == "Goalkeeper": return "Goleiro"
    if "Center Back" in p: return "Zagueiro"
    if "Back" in p: return "Lateral"                                   # inclui os alas (Wing Back)
    if p in ("Left Wing", "Right Wing", "Left Midfield", "Right Midfield", "Left Attacking Midfield", "Right Attacking Midfield"): return "Ponta"
    if "Forward" in p or p == "Secondary Striker": return "Centroavante"
    return "Meio-campista"


fs = []
for copa, s in COPAS.items():
    e = pd.read_parquet(SB / "consumo" / "eventos" / f"43_{s}.parquet", columns=["match_id", "team_name", "player_id", "position_name"]).dropna()
    e["funcao"] = e.position_name.astype(str).map(funcao)
    e["team_name"] = e.team_name.astype(str)
    camisa = pd.read_parquet(SB / "limpos" / "escalacoes.parquet", columns=["match_id", "player_id", "jersey_number", "player_name"], filters=[("match_id", "in", e.match_id.unique().tolist())])
    camisa = camisa.drop_duplicates("player_id")[["player_id", "jersey_number", "player_name"]]
    f = e.groupby(["team_name", "player_id", "funcao"]).size().rename("n").reset_index().sort_values("n").drop_duplicates("player_id", keep="last")
    fs.append(f.merge(camisa, on="player_id", validate="one_to_one").assign(copa=copa))
f = pd.concat(fs, ignore_index=True).rename(columns={"team_name": "time", "jersey_number": "camisa", "player_name": "nome_sb"}).replace({"time": {"United States": "USA"}})
f = f[["copa", "time", "camisa", "funcao", "nome_sb"]].astype({"copa": "int16", "camisa": "int8"})
assert not f.duplicated(["copa", "time", "camisa"]).any()
f.to_parquet(RAIZ / "dados" / "tratados" / "funcoes_statsbomb.parquet", compression="zstd", compression_level=19, index=False)
print(len(f), "jogadores com função")
print(r.groupby("copa").agg(linhas=("xg", "size"), xg_medio=("xg", "mean")).round(2))
