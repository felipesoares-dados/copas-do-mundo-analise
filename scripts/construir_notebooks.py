"""Monta os notebooks do estudo. Uso: python -X utf8 scripts/construir_notebooks.py [Passo_01 ...]
Depois: python -X utf8 -E scripts/executar_notebooks.py [Passo_01 ...]"""
import json
import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1] / "notebooks"
LIVROS: dict[str, list] = {}
atual: list = []


def livro(nome: str) -> None:
    global atual
    atual = LIVROS[nome] = []


def md(t: str) -> None: atual.append(("markdown", t.strip("\n")))
def py(t: str) -> None: atual.append(("code", t.strip("\n")))


# =====================================================================================================================
livro("Passo_01_limpeza_dos_dados")
md("""
# Passo 01: limpeza dos dados das Copas

De onde saímos: 360 jogos das Copas de **2010, 2014, 2018, 2022 e 2026**, do jeito que a API-Football entregou.
Aonde chegamos: cinco tabelas limpas, conferidas e bem mais leves, prontas para as análises dos próximos passos.

| Etapa | O que faz |
|---|---|
| 1. Coleta | o que cada Copa tem |
| 2. Do JSON para tabelas | uma linha por jogo, time, jogador, evento e escalação |
| 3. Primeira olhada | tamanho, tipos e memória |
| 4. Textos que são números | "46%" vira 46 |
| 5. Vazios | o que é zero e o que é falta de dado |
| 6. Nomes | uma seleção com dois nomes, jogadores com grafias diferentes |
| 7. Registros errados | gols que não são gols do jogo |
| 8. Outliers | valores impossíveis |
| 9. Medidas que mudaram de uma Copa para outra | o cuidado que decide como comparar |
| 10. Reduzir os tipos | `int64` vira `int8` quando cabe |
| 11. Conferência final | gols, passes e minutos têm que bater |
""")
py("""
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("display.max_columns", 40, "display.width", 200)
BRUTOS, TRATADOS = Path("../dados/brutos"), Path("../dados/tratados")
COPAS = [2010, 2014, 2018, 2022, 2026]
""")
md("""
## 1. Coleta
O `scripts/coletar.py` pediu os jogos à API-Football e guardou a resposta sem mexer em nada. O arquivo bruto nunca é alterado: se a limpeza tiver um erro, dá para refazer tudo daqui.
""")
py("""
brutos = {ano: json.load(gzip.open(BRUTOS / f"copa_{ano}.json.gz", "rt", encoding="utf-8")) for ano in COPAS}

pd.DataFrame({ano: {"Jogos": len(jogos), "Com eventos": sum(bool(j["events"]) for j in jogos),
                    "Com escalação": sum(bool(j["lineups"]) for j in jogos),
                    "Com estatística do time": sum(bool(j["statistics"]) for j in jogos),
                    "Com estatística do jogador": sum(bool(j["players"]) for j in jogos)} for ano, jogos in brutos.items()}).T
""")
md("""
**O que isso decide:** comparar seleções e jogadores só é possível em **2018, 2022 e 2026**. De 2010 e 2014 dá para usar os resultados, os gols e as escalações.

## 2. Do JSON para tabelas
O JSON é cheio de caixas dentro de caixas. A função `achatar` abre as caixas: `{"passes": {"total": 32}}` vira a coluna `passes_total`.
""")
py("""
def achatar(d, prefixo=""):
    saida = {}
    for nome, valor in d.items():
        if isinstance(valor, dict):
            saida.update(achatar(valor, f"{prefixo}{nome}_"))
        else:
            saida[f"{prefixo}{nome}"] = valor
    return saida

jogos, times, jogadores, eventos, escalacoes = [], [], [], [], []
for ano, lista in brutos.items():
    for j in lista:
        chave = {"copa": ano, "jogo": j["fixture"]["id"]}
        jogos.append({**chave, "data": j["fixture"]["date"][:10], "fase": j["league"]["round"],
                      "situacao": j["fixture"]["status"]["short"], "duracao": j["fixture"]["status"]["elapsed"],
                      "casa": j["teams"]["home"]["name"], "fora": j["teams"]["away"]["name"],
                      "gols_casa": j["goals"]["home"], "gols_fora": j["goals"]["away"],
                      "penaltis_casa": j["score"]["penalty"]["home"], "penaltis_fora": j["score"]["penalty"]["away"]})
        for t in j["statistics"]:
            times.append({**chave, "time": t["team"]["name"], **{s["type"]: s["value"] for s in t["statistics"]}})
        for t in j["players"]:
            for p in t["players"]:
                jogadores.append({**chave, "time": t["team"]["name"], "id": p["player"]["id"], "jogador": p["player"]["name"],
                                  **achatar(p["statistics"][0])})
        for e in j["events"]:
            eventos.append({**chave, **achatar(e)})
        for t in j["lineups"]:
            for p in t["startXI"]:
                escalacoes.append({**chave, "time": t["team"]["name"], "formacao": t["formation"], "id": p["player"]["id"],
                                   "jogador": p["player"]["name"], "lugar": p["player"]["grid"]})

tabelas = {"jogos": pd.DataFrame(jogos), "times": pd.DataFrame(times), "jogadores": pd.DataFrame(jogadores),
           "eventos": pd.DataFrame(eventos), "escalacoes": pd.DataFrame(escalacoes)}
""")
md("## 3. Primeira olhada")
py("""
def memoria(df):
    return df.memory_usage(deep=True).sum() / 1024

antes = {nome: memoria(df) for nome, df in tabelas.items()}
pd.DataFrame({nome: {"Linhas": len(df), "Colunas": df.shape[1], "Memória (KB)": round(antes[nome]),
                     "Tipos": ", ".join(f"{n} {t}" for t, n in df.dtypes.astype(str).value_counts().items())}
              for nome, df in tabelas.items()}).T
""")
py("""tabelas["times"].iloc[[0, -1]].T""")
md("""
Dois problemas já aparecem:
- **Posse de bola e % de passes** são texto, por causa do sinal de `%`.
- **`expected_goals`** (gols esperados) só existe em 2026.

## 4. Textos que são números
""")
py("""
t = tabelas["times"].rename(columns={
    "Shots on Goal": "no_alvo", "Shots off Goal": "para_fora", "Total Shots": "finalizacoes", "Blocked Shots": "bloqueadas",
    "Shots insidebox": "dentro_da_area", "Shots outsidebox": "fora_da_area", "Fouls": "faltas", "Corner Kicks": "escanteios",
    "Offsides": "impedimentos", "Ball Possession": "posse", "Yellow Cards": "amarelos", "Red Cards": "vermelhos",
    "Goalkeeper Saves": "defesas", "Total passes": "passes", "Passes accurate": "passes_certos", "Passes %": "passes_pct",
    "expected_goals": "xg", "goals_prevented": "gols_evitados"})
print("Antes: ", repr(t.posse.iloc[0]), "|", repr(t.passes_pct.iloc[0]), "|", repr(t.xg.iloc[-1]))
for c in t.columns[3:]:
    t[c] = pd.to_numeric(t[c].astype("string").str.rstrip("%"), errors="raise").astype("float64")
print("Depois:", t.posse.iloc[0], "|", t.passes_pct.iloc[0], "|", t.xg.iloc[-1])

p = tabelas["jogadores"].copy()
for c in ("games_rating", "passes_accuracy"):
    p[c] = pd.to_numeric(p[c], errors="raise").astype("float64")
""")
md("""
O `errors="raise"` é de propósito: se algum texto não virar número, o notebook para, em vez de criar um vazio escondido.

**Uma pegadinha:** a coluna `passes_accuracy` do jogador parece uma porcentagem, mas é a **quantidade** de passes certos. A prova é somar os jogadores e comparar com o time:
""")
py("""
soma = p.groupby(["jogo", "time"]).passes_accuracy.sum().rename("soma_dos_jogadores").reset_index()
prova = t[["jogo", "time", "passes_certos"]].merge(soma, on=["jogo", "time"])
print(f"Iguais em {(prova.passes_certos == prova.soma_dos_jogadores).sum()} de {len(prova)} casos")
print(f"Mas a tabela de times tem {len(t)} linhas: {len(t) - len(prova)} sumiram na junção. A etapa 6 explica por quê.")
""")
md("""
## 5. Vazios
Quantos por cento de cada coluna está vazio, só entre quem **entrou em campo**?
""")
py("""
jogou = p.games_minutes.notna()
print(f"{(~jogou).sum()} linhas são de reservas que não entraram; {jogou.sum()} são de quem jogou")
vazios = p[jogou].groupby("copa").agg(lambda s: round(100 * s.isna().mean())).T
vazios.loc[["goals_total", "goals_assists", "shots_total", "passes_total", "passes_key", "tackles_total", "duels_total", "games_rating"]].astype(int)
""")
md("""
**A assistência entrega o segredo.** Em 2018 e 2022 ela está vazia para 94% dos jogadores; em 2026, só para 2%. Não é que faltava dado: em 2026 a API passou a escrever `0` onde antes deixava vazio. Então, para quem jogou, **vazio quer dizer zero**.

A nota é diferente: ninguém tira nota zero. Vazio na nota quer dizer "jogou pouco para ser avaliado", e fica vazio.
""")
py("""
contagens = [c for c in p.columns if c.split("_")[0] in ("offsides", "shots", "goals", "passes", "tackles", "duels", "dribbles", "fouls", "cards", "penalty")]
banco = p[~jogou]
print("Cartões de quem estava no banco:", int(banco.cards_yellow.sum() + banco.cards_red.sum()), "(saem da tabela de quem jogou)")
p = p[jogou].copy()                                        # fica só quem entrou em campo
soma_antes = p[contagens].sum()
p[contagens] = p[contagens].fillna(0)
assert (p[contagens].sum() == soma_antes).all()            # trocar vazio por zero não pode mudar nenhum total

nulos_de_time = ["impedimentos", "amarelos", "vermelhos", "defesas"]
t[nulos_de_time] = t[nulos_de_time].fillna(0)              # mesmo raciocínio: não houve
print("Vazios que sobraram em jogadores:", p.isna().sum()[lambda s: s > 0].to_dict())
print("Vazios que sobraram em times:    ", t.isna().sum()[lambda s: s > 0].to_dict(), "(2018 e 2022 não têm xG na API)")
""")
md("""
## 6. Nomes
**Seleções:** o nome do time tem que ser o mesmo em todas as tabelas, senão a junção perde linhas sem avisar.
""")
py("""
e, l, j = tabelas["eventos"], tabelas["escalacoes"], tabelas["jogos"]
oficiais = set(j.casa) | set(j.fora)
for nome, df, col in (("times", t, "time"), ("jogadores", p, "time"), ("eventos", e, "team_name"), ("escalacoes", l, "time")):
    print(f"{nome:11s} nomes que não existem na tabela de jogos: {set(df[col]) - oficiais or 'nenhum'}")
troca = {"Czechia": "Czech Republic"}
p["time"], e["team_name"], l["time"] = p.time.replace(troca), e.team_name.replace(troca), l.time.replace(troca)
assert set(p.time) | set(e.team_name) | set(l.time) <= oficiais
""")
md("**Jogadores:** o mesmo `id` aparece com grafias diferentes de uma Copa para outra. O nome que vale é o mais recente.")
py("""
grafias = p.groupby("id").jogador.unique()
print(f"{(grafias.str.len() > 1).sum()} jogadores com mais de uma grafia. Exemplos:")
for nomes in grafias[grafias.str.len() > 1].head(4):
    print("  ", " / ".join(nomes))
nome_final = p.sort_values(["copa", "jogo"]).groupby("id").jogador.last()
p["jogador"] = p.id.map(nome_final)
assert p.groupby("id").jogador.nunique().max() == 1
""")
md("""
## 7. Registros errados
A soma dos gols na lista de eventos tem que dar o placar. Dá?
""")
py("""
def gols_por_jogo(ev):
    return ev.groupby("jogo").size().reindex(j.jogo, fill_value=0).to_numpy()

placar = (j.gols_casa + j.gols_fora).to_numpy()
gol = e[(e.type == "Goal") & (e.detail != "Missed Penalty")].merge(j[["jogo", "situacao"]], on="jogo")
print("1. Todos os registros de gol:           ", (gols_por_jogo(gol) != placar).sum(), "jogos não batem")

# disputa de pênaltis: às vezes vem marcada no comentário, às vezes não (2010, 2014 e 2018)
disputa = (gol.comments == "Penalty Shootout") | ((gol.situacao == "PEN") & (gol.time_elapsed >= 120) & (gol.detail == "Penalty"))
gol = gol[~disputa]
print("2. Sem a disputa de pênaltis:           ", (gols_por_jogo(gol) != placar).sum(), "jogos não batem")

# registros sem jogador: sobra de um lance anulado
print("   registros de gol sem nome de jogador:", gol.player_name.isna().sum())
gol = gol[gol.player_name.notna()]
print("3. Sem os registros sem nome:           ", (gols_por_jogo(gol) != placar).sum(), "jogos não batem")
""")
py("""
gols = gol.rename(columns={"time_elapsed": "minuto", "team_name": "time", "player_id": "id", "player_name": "jogador", "assist_id": "assistencia_id",
                           "assist_name": "assistencia", "detail": "tipo"})[["copa", "jogo", "minuto", "time", "id", "jogador", "assistencia_id", "assistencia", "tipo"]]
gols["tipo"] = gols.tipo.map({"Normal Goal": "gol", "Penalty": "pênalti", "Own Goal": "contra"})
assert gols.tipo.notna().all() and len(gols) == placar.sum()

pen = e[(e.type == "Goal") & e.detail.isin(["Penalty", "Missed Penalty"])].merge(j[["jogo", "situacao"]], on="jogo")
pen = pen[~((pen.comments == "Penalty Shootout") | ((pen.situacao == "PEN") & (pen.time_elapsed >= 120)))]
t = t.merge(pen.groupby(["jogo", "team_name"]).size().rename("penaltis").reset_index().rename(columns={"team_name": "time"}), on=["jogo", "time"], how="left").fillna({"penaltis": 0})
print(len(gols), "gols nas cinco Copas:", gols.tipo.value_counts().to_dict())
""")
md("""
Agora que a lista de gols bate com todos os placares, ela serve para conferir a estatística de cada jogador:
""")
py("""
lista = gols[gols.tipo != "contra"].groupby(["jogo", "id"]).size()
marcou = pd.MultiIndex.from_frame(p[["jogo", "id"]]).map(lista).fillna(0).to_numpy()
errado = p.goals_total.to_numpy() != marcou
print("Gols diferentes entre a estatística e a lista:", errado.sum())
for _, r in p[errado].assign(certo=marcou[errado]).iterrows():
    print(f"   {r.jogador} ({r.time}, {r.copa}): a estatística diz {r.goals_total:.0f}, a lista diz {r.certo:.0f}")
p["goals_total"] = marcou                              # vale a lista, porque ela bate com o placar
""")
md("## 8. Outliers\nPrimeiro o impossível, depois o estranho.")
py("""
regras = {"minutos acima de 120": p.games_minutes > 120, "nota fora de 0 a 10": (p.games_rating < 0) | (p.games_rating > 10),
          "mais passes certos do que passes": p.passes_accuracy > p.passes_total, "mais duelos ganhos do que disputados": p.duels_won > p.duels_total,
          "mais dribles certos do que tentados": p.dribbles_success > p.dribbles_attempts, "mais finalizações no alvo do que o total": p.shots_on > p.shots_total,
          "jogador repetido no mesmo jogo": p.duplicated(["jogo", "id"])}
print("Impossíveis")
for nome, erro in regras.items():
    print(f"  {nome}: {erro.sum()}")
soma_posse = t.groupby("jogo").posse.sum()
print(f"  posse dos dois times que não soma 100: {(soma_posse != 100).sum()}")
minutos = p.groupby(["jogo", "time"]).games_minutes.sum().rename("minutos").reset_index().merge(j[["jogo", "duracao"]], on="jogo")
print(f"\\nEstranhos\\n  times com menos de 95% dos minutos possíveis (11 x duração): {(minutos.minutos < 0.95 * 11 * minutos.duracao).sum()} de {len(minutos)}, por expulsão ou lesão sem troca")
print("  recordes, para conferir a olho:")
for col, rotulo in (("passes_total", "passes"), ("shots_total", "finalizações"), ("dribbles_attempts", "dribles tentados")):
    r = p.loc[p[col].idxmax()]
    print(f"    {rotulo}: {r[col]:.0f}, {r.jogador} ({r.time}, {r.copa})")
""")
md("""
## 9. Medidas que mudaram de uma Copa para outra
Antes de comparar jogadores de Copas diferentes, uma pergunta: a API contou do mesmo jeito nas três? A média de cada jogador por 90 minutos deveria ser parecida.
""")
py("""
medidas = {"passes_total": "Passes", "tackles_total": "Desarmes", "shots_total": "Finalizações", "duels_total": "Duelos disputados",
           "dribbles_attempts": "Dribles tentados", "dribbles_success": "Dribles certos", "dribbles_past": "Foi driblado", "tackles_blocks": "Bloqueios"}
s = p.groupby("copa")[list(medidas) + ["games_minutes"]].sum()
por90 = (s[list(medidas)].div(s.games_minutes, axis=0) * 90).T.rename(index=medidas)
por90["2018 comparado a 2026"] = (100 * (por90[2018] / por90[2026] - 1)).round().astype(int).astype(str) + "%"
por90.round(2)
""")
md("""
Passes, desarmes e finalizações são estáveis. Mas em 2018 a API contou **mais duelos e mais dribles certos** e **menos bloqueios**. Isso é mudança na forma de medir, não no futebol.

**Decisão:** daqui para a frente, cada time e cada jogador é comparado **com os da mesma Copa**. Assim, "melhor que 90% dos atacantes" quer dizer a mesma coisa em 2018 e em 2026.

## 10. Reduzir os tipos
O pandas guarda todo inteiro em `int64`, que vai até 9 quintilhões. Um jogador não faz nem 200 passes por jogo: cabe em `int16`, e quase tudo cabe em `int8`.

| Tipo | Guarda até | Espaço por valor |
|---|---|---|
| `int8` | 127 | 1 byte |
| `int16` | 32.767 | 2 bytes |
| `int32` | 2,1 bilhões | 4 bytes |
| `int64` | 9 quintilhões | 8 bytes |
| `float32` | uns 7 dígitos de precisão | 4 bytes |
| `category` | textos que se repetem | 1 ou 2 bytes, mais a lista de textos |
""")
py("""
def reduzir(df):
    df = df.copy()
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_bool_dtype(s) or pd.api.types.is_datetime64_any_dtype(s):
            continue
        if pd.api.types.is_numeric_dtype(s):
            cheio = s.dropna()
            if (cheio % 1 == 0).all():                                     # só tem inteiros
                if s.isna().any():
                    maior = cheio.abs().max()
                    df[c] = s.astype("Int8" if maior <= 127 else "Int16" if maior <= 32767 else "Int32")   # inteiro que aceita vazio
                else:
                    df[c] = pd.to_numeric(s.astype("int64"), downcast="integer")
            else:
                df[c] = s.astype("float32")
        elif s.nunique() <= len(s) / 2:
            df[c] = s.astype("category")
    return df

j["data"] = pd.to_datetime(j.data)
j["fase"] = j.fase.replace({"8th Finals": "Oitavas", "Round of 16": "Oitavas", "Round of 32": "16 avos", "Quarter-finals": "Quartas", "Semi-finals": "Semifinal",
                            "3rd Place Final": "3º lugar"}).str.replace(r"Group [Ss]tage - ", "Grupos ", regex=True)
p = p.rename(columns={"games_minutes": "minutos", "games_position": "posicao", "games_rating": "nota", "games_captain": "capitao", "games_substitute": "reserva",
    "games_number": "camisa", "offsides": "impedimentos", "shots_total": "finalizacoes", "shots_on": "no_alvo", "goals_total": "gols", "goals_conceded": "gols_sofridos",
    "goals_assists": "assistencias", "goals_saves": "defesas", "passes_total": "passes", "passes_key": "passes_finalizacao", "passes_accuracy": "passes_certos",
    "tackles_total": "desarmes", "tackles_blocks": "bloqueios", "tackles_interceptions": "interceptacoes", "duels_total": "duelos", "duels_won": "duelos_ganhos",
    "dribbles_attempts": "dribles", "dribbles_success": "dribles_certos", "dribbles_past": "foi_driblado", "fouls_drawn": "faltas_sofridas",
    "fouls_committed": "faltas_cometidas", "cards_yellow": "amarelos", "cards_red": "vermelhos", "penalty_won": "penaltis_sofridos",
    "penalty_commited": "penaltis_cometidos", "penalty_scored": "penaltis_gols", "penalty_missed": "penaltis_perdidos", "penalty_saved": "penaltis_defendidos"})
cheias = {"jogos": j, "times": t, "jogadores": p, "gols": gols, "escalacoes": l}
limpas = {nome: reduzir(df.reset_index(drop=True)) for nome, df in cheias.items()}

exemplo = ["copa", "jogo", "id", "minutos", "passes", "gols", "nota", "time"]
pd.DataFrame({"Antes": cheias["jogadores"][exemplo].dtypes.astype(str), "Depois": limpas["jogadores"][exemplo].dtypes.astype(str),
              "Maior valor": [cheias["jogadores"][c].max() if c != "time" else f"{cheias['jogadores'][c].nunique()} nomes" for c in exemplo]})
""")
py("""
resumo = pd.DataFrame({nome: {"Antes (KB)": memoria(cheias[nome]), "Depois (KB)": memoria(limpas[nome])} for nome in cheias}).T
resumo.loc["Total"] = resumo.sum()
resumo["Redução"] = (100 * (1 - resumo["Depois (KB)"] / resumo["Antes (KB)"])).round().astype(int).astype(str) + "%"
resumo.round(0).astype({"Antes (KB)": int, "Depois (KB)": int})
""")
md("**A redução não pode mudar nenhum valor.** Comparo coluna por coluna, antes e depois:")
py("""
def texto(s):
    return s.astype(object).where(s.notna(), "").astype(str)

for nome in cheias:
    a, b = cheias[nome].reset_index(drop=True), limpas[nome]
    for c in a.columns:
        if pd.api.types.is_numeric_dtype(a[c]):
            x, y = a[c].astype("float64").to_numpy(), b[c].astype("float64").to_numpy()
            assert np.allclose(x, y, rtol=1e-6, equal_nan=True), (nome, c)
        else:
            assert (texto(a[c]) == texto(b[c])).all(), (nome, c)
print("Nenhum valor mudou.")
""")
md("## 11. Conferência final e gravação")
py("""
J, T, P, G = (limpas[n] for n in ("jogos", "times", "jogadores", "gols"))
assert len(J) == 360 and J.jogo.is_unique
assert (T.groupby("jogo").size() == 2).all() and T.jogo.nunique() == 232                # 64 + 64 + 104 jogos
assert set(T.jogo) == set(P.jogo) == set(J[J.copa >= 2018].jogo)
soma = P.groupby(["jogo", "time"], observed=True).passes.sum().reset_index().merge(T[["jogo", "time", "passes"]], on=["jogo", "time"])
print("Passes dos jogadores = passes do time:", (soma.passes_x == soma.passes_y).sum(), "de", len(soma), "| maior diferença:", (soma.passes_x - soma.passes_y).abs().max())
placares = J[J.copa >= 2018].assign(g=lambda d: d.gols_casa.astype(int) + d.gols_fora).groupby("copa").g.sum()
feitos = P.groupby("copa").gols.sum() + G[(G.tipo == "contra") & (G.copa >= 2018)].groupby("copa").size()
print("Gols dos jogadores + gols contra: ", feitos.to_dict())
print("Gols dos placares:                ", placares.to_dict())
assert (feitos == placares).all()

TRATADOS.mkdir(parents=True, exist_ok=True)
for nome, df in limpas.items():
    arq = TRATADOS / f"{nome}.parquet"
    df.to_parquet(arq, compression="zstd", compression_level=19, index=False)
    volta = pd.read_parquet(arq)
    assert len(volta) == len(df) and all((texto(volta[c]) == texto(df[c])).all() for c in df.columns), nome    # lê de volta e compara
    print(f"{nome + '.parquet':20s} {len(df):6d} linhas  {arq.stat().st_size / 1024:4.0f} KB")
""")
md("""
## O que levar daqui
1. **Vazio não é tudo igual:** nos lances, é zero; na nota, é falta de avaliação.
2. **O placar é o juiz:** foi ele que revelou os gols da disputa de pênaltis misturados com os do jogo.
3. **Comparar só dentro da mesma Copa**, porque a contagem de duelos, dribles e bloqueios mudou.
4. **Reduzir os tipos não muda nenhum valor** e deixa as tabelas bem menores.

Próximo: **Passo 02**, comparar as seleções.
""")

# =====================================================================================================================
COMECO = """
import matplotlib.pyplot as plt
import pandas as pd

from src import copas as c

pd.set_option("display.max_columns", 40, "display.width", 200)
dados = c.ler()
jogos = c.por_jogo(dados)                     # uma linha por time em cada jogo, com os números do adversário ao lado
valores, supera = c.selecoes(jogos)           # números por 90 minutos e quantas seleções cada uma supera
"""
livro("Passo_02_comparar_selecoes")
md("""
# Passo 02: comparar as seleções

Que seleção foi melhor em quê? O Passo 01 deixou os dados limpos; aqui eles viram comparação.

**As regras**
- **Por 90 minutos:** quem jogou prorrogação ou mais partidas não leva vantagem.
- **Só dentro da mesma Copa:** a forma de contar duelos e dribles mudou entre 2018 e 2026.
- **"Supera 80":** foi melhor que 80 em cada 100 seleções daquela Copa. Em gols sofridos, por exemplo, supera quem sofreu **menos** gols.
- **No gráfico de área, para fora é sempre melhor.** Por isso as pontas dizem "sofre poucos gols" e "cede poucas chances".
- **Chances (xG, gols esperados):** quantos gols aquelas finalizações costumam render. Pênaltis ficam de fora, porque um só vale quase 0,8 gol. Em 2018 e 2022 o xG é da StatsBomb; em 2026, da API-Football.
""")
py(COMECO)
md("## 1. Quem criou mais e quem cedeu menos em 2026\nO canto de cima à direita é onde toda seleção quer estar.")
py("""
f = c.mapa(valores, 2026, {"Brasil": c.AZUL, "Espanha": c.VERMELHO})
c.salvar(f, "02_mapa_2026"); plt.show()
""")
md("""
A Espanha, campeã, ficou sozinha no alto. O Brasil está entre os que mais criaram, mas cedeu mais chances do que ela.

## 2. Dez seleções lado a lado
""")
py("""
dez = ["Espanha", "Argentina", "França", "Inglaterra", "Brasil", "Alemanha", "Portugal", "Holanda", "Noruega", "Marrocos"]
f = c.tabela_calor(supera, valores, 2026, dez, "Dez seleções da Copa de 2026, lado a lado",
                   "O número é o valor por 90 minutos; a cor diz a posição entre as 48: quanto mais azul, mais perto da melhor; quanto mais laranja, mais perto da pior.", {"Brasil": c.AZUL})
c.salvar(f, "02_dez_selecoes"); plt.show()
""")
md("## 3. Duas seleções, frente a frente\nO gráfico de área mostra o perfil inteiro. À direita, quem vai melhor em cada item.")
py("""
f = c.comparar_selecoes(valores, supera, ("Brasil", 2026), ("Espanha", 2026), cores=(c.AZUL, c.VERMELHO))
c.salvar(f, "02_brasil_x_espanha"); plt.show()
""")
md("""
O ataque foi parecido. A diferença está em ter a bola e em não deixar o adversário finalizar: a Espanha foi a que menos cedeu chances e a que menos sofreu gols nas 48.

A campeã de 2022 contra a campeã de 2026, cada uma medida na própria Copa:
""")
py("""
f = c.comparar_selecoes(valores, supera, ("Argentina", 2022), ("Espanha", 2026), cores=("#3E8FC7", c.VERMELHO))
c.salvar(f, "02_campeas"); plt.show()
""")
md("""
## 4. A força dos adversários muda a conta?
Golear um time fraco infla os números. Aqui, as chances de cada seleção são divididas pelo que **aqueles mesmos adversários** criaram e cederam nos outros jogos deles. `1` é o normal; em "cedeu", menos é melhor.
""")
py("""
n = c.contra_o_normal(jogos, 2026)
n.loc[dez].sort_values("lugar_cedeu").rename(columns={"criou": "Criou (1 = normal)", "cedeu": "Cedeu (1 = normal)", "lugar_criou": "Lugar em criar", "lugar_cedeu": "Lugar em ceder menos"}).round(2)
""")
md("## 5. Escolha você\nDuas seleções, cada uma na Copa que quiser (2018, 2022 ou 2026). Os botões funcionam com o notebook aberto no computador, depois de rodar tudo.")
py("""c.painel_selecoes(valores, supera, ("Brasil", 2026), ("Argentina", 2026))""")
md("""
## Limites
- Uma Copa tem de 3 a 8 jogos por seleção: um jogo muda bastante a média.
- Quem cai na fase de grupos enfrentou outros adversários. A seção 4 corrige só uma parte disso.
- O xG vem de duas empresas. Por isso a comparação entre Copas é pela **posição**, não pelo número.

Próximo: **Passo 03**, comparar os jogadores.
""")

# =====================================================================================================================
livro("Passo_03_comparar_jogadores")
md("""
# Passo 03: comparar os jogadores

O gráfico de área com 17 estatísticas, agora para as Copas de 2018, 2022 e 2026.

**As regras**
- Cada jogador é comparado com os da **mesma função** e da **mesma Copa**: ponta com ponta, zagueiro com zagueiro.
- Só entra quem jogou **180 minutos ou mais**, o equivalente a dois jogos inteiros.
- Goleiros têm as próprias estatísticas.
- Para fora é sempre melhor. Onde menos é melhor, a ponta já diz: "é pouco driblado", "comete poucas faltas".
""")
py(COMECO + "jogadores = c.jogadores(dados)                # uma linha por jogador em cada Copa\n")
md("""
## 1. De onde vem a função
Em 2026 ela vem do desenho tático da API: o jogador mais aberto da linha de ataque é ponta, e assim por diante. Antes de confiar, um teste: em 2022 e 2018 existe outra fonte, a StatsBomb. As duas concordam?
""")
py("""
q = jogadores[(jogadores.minutos >= c.MIN_MINUTOS) & jogadores.funcao_desenho.notna() & (jogadores.copa < 2026)]
(100 * (q.funcao == q.funcao_desenho).groupby(q.copa).mean()).round().astype(int).astype(str).add("% de acordo").to_frame("Desenho da API x StatsBomb")
""")
md("""
Em 2022 as duas concordam quase sempre. Em 2018 não: o desenho da API trazia os jogadores fora de lugar. **Decisão:** 2018 e 2022 usam a função da StatsBomb, ligada pelo número da camisa; 2026 usa a da API.
""")
py("""
vale = jogadores[jogadores.minutos >= c.MIN_MINUTOS]
vale.pivot_table(index="funcao", columns="copa", values="id", aggfunc="count").loc[c.FUNCOES].rename_axis("Quantos jogadores por função", axis=0)
""")
md("## 2. Os pontas mais comentados de 2026")
py("""
f = c.comparar_jogadores(jogadores, ("Vinícius Júnior", 2026), ("Lamine Yamal", 2026), cores=(c.AZUL, c.VERMELHO))
c.salvar(f, "03_vini_x_yamal"); plt.show()
""")
md("""
Os dois tentaram dribles e finalizaram quase o mesmo tanto. O Vini fez mais gols e teve nota melhor; o Yamal participou mais do jogo, com mais passes e mais duelos, e ajudou mais na marcação.

## 3. O mesmo jogador em duas Copas
""")
py("""
f = c.comparar_jogadores(jogadores, ("Vinícius Júnior", 2022), ("Vinícius Júnior", 2026))
c.salvar(f, "03_vini_2022_x_2026"); plt.show()
""")
md("## 4. O camisa 10 de 2018 e o principal nome de 2026")
py("""
f = c.comparar_jogadores(jogadores, ("Neymar", 2018), ("Vinícius Júnior", 2026))
c.salvar(f, "03_neymar_x_vini"); plt.show()
""")
md("""
São dois jeitos de decidir. O Neymar organizava: supera todos os pontas de 2018 em passes para finalização e em faltas sofridas. O Vini definia: 4 gols em 5 jogos.

## 5. Os goleiros
""")
py("""
f = c.comparar_jogadores(jogadores, ("Alisson", 2026), ("Unai Simón", 2026), cores=(c.AZUL, c.VERMELHO))
c.salvar(f, "03_alisson_x_simon"); plt.show()
""")
md("""
O Unai Simón fez poucas defesas porque quase ninguém chutou contra ele. Fazer mais defesas mostra trabalho, não qualidade: o mais justo é a % de chutes defendidos.

## 6. Os melhores de 2026 em cada função, pela nota
""")
py("""
t = vale[vale.copa == 2026].sort_values("Nota média", ascending=False).groupby("funcao").head(3)
t = t.assign(lugar=t.groupby("funcao").cumcount() + 1, quem=t.jogador + " (" + t.time + ") " + t["Nota média"].map(lambda x: c.num(x)))
t.pivot(index="funcao", columns="lugar", values="quem").loc[c.FUNCOES].rename(columns=lambda x: f"{x}º").rename_axis(None, axis=0).rename_axis(None, axis=1)
""")
md("## 7. Escolha você\nEscreva parte do nome do jogador ou da seleção, escolha a Copa e clique em **Comparar**. Funciona com o notebook aberto no computador, depois de rodar tudo.")
py("""c.painel_jogadores(jogadores, ("Vinícius Júnior", 2026), ("Mbappé", 2026))""")
md("""
## Limites
- São poucos jogos: um gol a mais muda bastante a posição de um jogador.
- Itens raros, como bloqueios de um atacante, valem pouco: 1 lance pode separar o meio do topo da lista.
- A API não informa gols esperados por jogador, então não dá para saber quem aproveitou melhor as chances.
- A nota é uma conta automática da API-Football, não uma avaliação de treinador.

Próximo: **Passo 04**, o Brasil nas últimas Copas.
""")

# =====================================================================================================================
livro("Passo_04_brasil_nas_copas")
md("""
# Passo 04: o Brasil nas últimas cinco Copas

O que mudou no Brasil de 2010 a 2026? E por que ele saiu em cada uma?

- **2010 e 2014:** só há placares e gols.
- **2018, 2022 e 2026:** há estatística completa.
""")
py(COMECO + "jogadores = c.jogadores(dados)\nplacares = c.lados(dados)                     # as cinco Copas\n")
md("## 1. Todos os jogos")
py("""
f = c.campanhas(placares)
c.salvar(f, "04_todos_os_jogos"); plt.show()
""")
py("""
b = placares[placares.time == "Brasil"].assign(V=lambda d: d.gols > d.gols_sofridos, E=lambda d: d.gols == d.gols_sofridos, D=lambda d: d.gols < d.gols_sofridos)
r = b.groupby("copa").agg(Jogos=("jogo", "size"), Vitórias=("V", "sum"), Empates=("E", "sum"), Derrotas=("D", "sum"), Feitos=("gols", "sum"), Sofridos=("gols_sofridos", "sum"), Fim=("fase", "last"))
r.loc["Total"] = [*r.iloc[:, :6].sum(), ""]
r
""")
md("""
O Brasil só passou das quartas em 2014, em casa. Em 2026 saiu uma fase antes, nas oitavas, numa Copa que ganhou uma fase a mais.

## 2. Quem fez os gols
""")
py("""
f = c.artilheiros(dados["gols"], dados["jogadores"])
c.salvar(f, "04_artilheiros"); plt.show()
""")
md("""
## 3. O que mudou no time
Cada gráfico mostra a posição do Brasil entre as seleções daquela Copa.
""")
py("""
f = c.tres_copas(supera, valores)
c.salvar(f, "04_tres_copas"); plt.show()
""")
py("""
valores.xs("Brasil", level="time").drop(columns="Jogos").T.round(2)
""")
md("""
**Foi por causa dos adversários?** A mesma conta do Passo 02: chances divididas pelo que aqueles adversários costumavam criar e ceder.
""")
py("""
pd.DataFrame({copa: c.contra_o_normal(jogos, copa).loc["Brasil"] for copa in c.COPAS}).T.rename(columns={
    "criou": "Criou (1 = normal)", "cedeu": "Cedeu (1 = normal)", "lugar_criou": "Lugar em criar", "lugar_cedeu": "Lugar em ceder menos"}).round(2)
""")
md("""
Não foi só isso. Em 2018 e 2022 o Brasil foi **o que menos cedeu chances**, já descontada a força dos adversários. Em 2026 caiu para o 8º lugar: ainda bom, mas cedeu 67% do normal, contra 39% e 25% antes. No ataque, continuou entre os cinco primeiros.

## 4. As três eliminações
""")
py("""
f = c.eliminacoes(jogos, [(2018, "Bélgica"), (2022, "Croácia"), (2026, "Noruega")],
    "As eliminações: em 2018 e 2022 o Brasil criou muito mais; em 2026, não",
    "O jogo em que o Brasil saiu de cada Copa. Cada barra é a parte de um time no total do jogo.",
    "Em 2018 e 2022 o Brasil criou bem mais chances e mesmo assim saiu. Em 2026 a vantagem veio de dois pênaltis:\\nsem eles, os gols esperados foram quase iguais (1,03 a 1,05), e o Brasil teve só 34% da posse de bola.")
c.salvar(f, "04_eliminacoes"); plt.show()
""")
py("""
e = dados["gols"].merge(dados["jogos"][["jogo", "casa", "fora"]], on="jogo")
e[(e.copa == 2026) & (e.casa == "Brasil") & (e.fora == "Noruega")][["minuto", "time", "jogador", "tipo"]]
""")
md("## 5. Os melhores do Brasil em cada Copa")
py("""
f = c.notas_do_brasil(jogadores)
c.salvar(f, "04_notas"); plt.show()
""")
md("""
Casemiro é o único que aparece entre os cinco primeiros nas três Copas. Veja o volante em 2018 e em 2026:
""")
py("""
f = c.comparar_jogadores(jogadores, ("Casemiro", 2018), ("Casemiro", 2026))
c.salvar(f, "04_casemiro"); plt.show()
""")
md("""
## O que levar daqui
1. **O Brasil continua criando muito**: ficou entre os cinco primeiros nas três Copas, já descontados os adversários.
2. **A defesa deixou de ser a melhor**: foi 1ª em 2018 e em 2022, e 8ª em 2026.
3. **As eliminações não são iguais**: em 2018 e 2022 o Brasil criou bem mais e saiu; em 2026, sem os pênaltis, o jogo com a Noruega foi parelho.
4. **Com 5 jogos por Copa, isso é uma pista, não uma prova.**
""")

# =====================================================================================================================
if __name__ == "__main__":
    for nome, cels in LIVROS.items():
        if sys.argv[1:] and not any(f in nome for f in sys.argv[1:]):
            continue
        nb = {"cells": [{"id": f"c{i:02d}", "cell_type": k, "metadata": {}, "source": s.splitlines(keepends=True),
                         **({"outputs": [], "execution_count": None} if k == "code" else {})} for i, (k, s) in enumerate(cels)],
              "metadata": {"kernelspec": {"display_name": "Python (machine_learning)", "language": "python", "name": "machine_learning"},
                           "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
        (PASTA / f"{nome}.ipynb").write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
        print("montado:", nome)
