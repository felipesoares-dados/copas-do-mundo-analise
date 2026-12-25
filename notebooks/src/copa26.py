"""Contas e gráficos do estudo Brasil x Espanha na Copa de 2026 (dados: API-Football)."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter

RAIZ = Path(__file__).resolve().parents[2]
COR = {"Brazil": "#1F5FBF", "Spain": "#C60B1E"}          # azul e vermelho: separáveis também por daltônicos
CLARA = {"Brazil": "#A9C3EA", "Spain": "#EDA6AD"}
CINZA, TINTA, FRACA = "#B4B8BD", "#22262B", "#5F666E"
PT = {"Brazil": "Brasil", "Spain": "Espanha", "Morocco": "Marrocos", "Haiti": "Haiti", "Scotland": "Escócia",
      "Japan": "Japão", "Norway": "Noruega", "Cape Verde Islands": "Cabo Verde", "Saudi Arabia": "Arábia Saudita",
      "Uruguay": "Uruguai", "Austria": "Áustria", "Portugal": "Portugal", "Belgium": "Bélgica", "France": "França",
      "Argentina": "Argentina", "Colombia": "Colômbia", "Canada": "Canadá", "Germany": "Alemanha", "England": "Inglaterra",
      "Türkiye": "Turquia", "Senegal": "Senegal", "Mexico": "México", "Switzerland": "Suíça", "Ghana": "Gana", "Sweden": "Suécia"}
XG_PENALTI = 0.79                                        # valor usual de um pênalti em gols esperados
MIN_MINUTOS = 270                                        # equivale a três jogos completos

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#C9CDD2", "axes.labelcolor": FRACA, "xtick.color": FRACA, "ytick.color": TINTA,
                     "text.color": TINTA, "figure.facecolor": "white"})


def ler() -> dict:
    d = {n: pd.read_parquet(RAIZ / "dados" / f"{n}.parquet") for n in ("jogos", "times", "jogadores", "eventos")}
    d["jogadores"]["time"] = d["jogadores"]["time"].replace("Czechia", "Czech Republic")   # a API usa os dois nomes
    return d


def por_jogo(d: dict) -> pd.DataFrame:
    """Uma linha por time em cada jogo, com os números dele e os do adversário (final _adv)."""
    j, t, e = d["jogos"], d["times"], d["eventos"]
    lados = pd.concat([j.assign(time=j.casa, gols=j.gols_casa, sofridos=j.gols_fora),
                       j.assign(time=j.fora, gols=j.gols_fora, sofridos=j.gols_casa)])
    o = t.merge(lados[["jogo", "time", "data", "fase", "minutos_jogo", "gols", "sofridos"]], on=["jogo", "time"],
                validate="one_to_one")
    pen = e[(e.type == "Goal") & e.detail.isin(["Penalty", "Missed Penalty"]) & (e.comments != "Penalty Shootout")]
    pen = pen.groupby(["jogo", "team_name"]).size().rename("penaltis").reset_index().rename(columns={"team_name": "time"})
    o = o.merge(pen, on=["jogo", "time"], how="left").fillna({"penaltis": 0})
    o["xg"] = o["expected_goals"]
    o["xg_sem"] = o.xg - XG_PENALTI * o.penaltis
    adv = o[["jogo", "time", "xg", "xg_sem", "Total Shots", "Shots on Goal", "Shots insidebox"]]
    o = o.merge(adv, on="jogo", suffixes=("", "_adv"))
    return o[o.time != o.time_adv].sort_values(["time", "data"]).reset_index(drop=True)


COLUNAS = {   # nome no estudo: (coluna, "por90" ou "media", maior é melhor?)
    "Chances criadas (xG sem pênalti)": ("xg_sem", True), "Finalizações": ("Total Shots", True),
    "Finalizações no alvo": ("Shots on Goal", True), "Passes": ("Total passes", True), "Posse de bola": ("Ball Possession", True),
    "Chances cedidas (xG sem pênalti)": ("xg_sem_adv", False), "Finalizações sofridas": ("Total Shots_adv", False),
    "Finalizações sofridas no alvo": ("Shots on Goal_adv", False), "Gols sofridos": ("sofridos", False)}


def resumo_times(o: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Valor por 90 minutos (posse: média dos jogos) e colocação entre as 48 seleções."""
    s, m = o.groupby("time").sum(numeric_only=True), o.groupby("time").mean(numeric_only=True)
    v = pd.DataFrame({n: m[c] if c == "Ball Possession" else s[c] * 90 / s.minutos_jogo for n, (c, _) in COLUNAS.items()})
    r = pd.DataFrame({n: v[n].rank(ascending=not maior, method="min").astype(int) for n, (_, maior) in COLUNAS.items()})
    return v, r


def contra_o_normal(o: pd.DataFrame) -> pd.DataFrame:
    """Chances de cada time divididas pelo que os mesmos adversários criaram e cederam nos outros jogos deles.

    1,00 = o normal para aqueles adversários. Criar acima de 1 é bom; ceder abaixo de 1 é bom."""
    linhas = {}
    for t, jogos in o.groupby("time"):
        criaria = cederia = 0.0
        for r in jogos.itertuples():
            outros = o[(o.time == r.time_adv) & (o.jogo != r.jogo)]
            criaria += outros.xg_sem_adv.sum() / outros.minutos_jogo.sum() * r.minutos_jogo
            cederia += outros.xg_sem.sum() / outros.minutos_jogo.sum() * r.minutos_jogo
        linhas[t] = {"criou": jogos.xg_sem.sum() / criaria, "cedeu": jogos.xg_sem_adv.sum() / cederia}
    n = pd.DataFrame(linhas).T
    return n.assign(lugar_criou=n.criou.rank(ascending=False).astype(int), lugar_cedeu=n.cedeu.rank().astype(int))


def resumo_jogadores(p: pd.DataFrame) -> pd.DataFrame:
    p = p[p.games_minutes.fillna(0) > 0].copy()
    p["peso"] = p.games_minutes.where(p.games_rating.notna())
    p["nota_x"] = p.games_rating * p.games_minutes
    soma = ["games_minutes", "goals_total", "goals_assists", "passes_key", "passes_total", "passes_accuracy", "tackles_total",
            "tackles_interceptions", "duels_total", "duels_won", "dribbles_success", "peso", "nota_x"]
    g = p.groupby("id")[soma].sum()
    g.insert(0, "jogador", p.groupby("id").jogador.first())
    g.insert(1, "time", p.groupby("id").time.first())
    g.insert(2, "jogos", p.groupby("id").size())
    g["nota"] = g.nota_x / g.peso
    por90 = lambda x: x * 90 / g.games_minutes
    g["Gols + assistências"] = por90(g.goals_total + g.goals_assists)
    g["Passes para finalização"] = por90(g.passes_key)
    g["Dribles certos"] = por90(g.dribbles_success)
    g["Desarmes + interceptações"] = por90(g.tackles_total + g.tackles_interceptions)
    g["Duelos ganhos"] = por90(g.duels_won)
    g["Passes certos"] = por90(g.passes_accuracy)
    return g.rename(columns={"games_minutes": "minutos"}).drop(columns=["peso", "nota_x"]).reset_index(drop=True)


v1 = lambda x, c=2: f"{x:.{c}f}".replace(".", ",")


VIRGULA = FuncFormatter(lambda x, _: f"{x:g}".replace(".", ","))


def _titulo(fig, titulo, sub, y=1.0):
    fig.text(0.01, y, titulo, fontsize=14.5, fontweight="bold", va="bottom")
    fig.text(0.01, y - 0.008, sub, fontsize=10.5, color=FRACA, va="top")


def grafico_jogos(o: pd.DataFrame):
    """Chances criadas (cor) e cedidas (cinza) em cada jogo; a parte clara é de pênalti."""
    fig, eixos = plt.subplots(1, 2, figsize=(12, 6.2), sharex=True, gridspec_kw={"wspace": 0.42})
    for ax, t in zip(eixos, ("Brazil", "Spain")):
        d = o[o.time == t].reset_index(drop=True)
        for i, r in d.iterrows():
            ax.barh(i - 0.19, r.xg_sem, 0.34, color=COR[t])
            ax.barh(i - 0.19, r.xg - r.xg_sem, 0.34, left=r.xg_sem, color=CLARA[t])
            ax.barh(i + 0.19, r.xg_adv, 0.34, color=CINZA)
            ax.text(r.xg + 0.06, i - 0.19, v1(r.xg), va="center", fontsize=9.5, fontweight="bold")
            ax.text(r.xg_adv + 0.06, i + 0.19, v1(r.xg_adv), va="center", fontsize=9.5, color=FRACA)
        ax.set_yticks(range(len(d)), [f"{int(r.gols)} x {int(r.sofridos)} {PT[r.time_adv]}" + ("\n(prorrogação)" if r.minutos_jogo > 90 else "") for r in d.itertuples()])
        ax.set_ylim(7.6, -0.6); ax.set_xlim(0, 4.9); ax.tick_params(length=0)
        ax.set_title(f"{PT[t]}: {len(d)} jogos", loc="left", color=COR[t], fontweight="bold", fontsize=12)
        ax.set_xlabel("gols esperados no jogo")
        ax.legend(handles=[Patch(color=COR[t], label="criou"), Patch(color=CLARA[t], label="criou, de pênalti"),
                           Patch(color=CINZA, label="cedeu ao adversário")], frameon=False, fontsize=9.5,
                  loc="lower right" if t == "Brazil" else "upper right", bbox_to_anchor=(1.02, 0.02) if t == "Brazil" else (1.06, 1.02))
    _titulo(fig, "A Espanha quase não deixou ninguém criar chance", "Placar com o time do painel primeiro. Gols esperados (xG): "
            "quantos gols as chances do jogo costumam render.", 0.99)
    return fig


def grafico_mapa(v: pd.DataFrame):
    x, y = v["Chances criadas (xG sem pênalti)"], v["Chances cedidas (xG sem pênalti)"]
    fig, ax = plt.subplots(figsize=(9.5, 6.6))
    ax.axvline(x.mean(), color="#DDE0E4", lw=1, zorder=0); ax.axhline(y.mean(), color="#DDE0E4", lw=1, zorder=0)
    ax.scatter(x, y, s=46, color=CINZA, edgecolor="white", linewidth=1.2)
    for t in ("Brazil", "Spain"):
        ax.scatter(x[t], y[t], s=150, color=COR[t], edgecolor="white", linewidth=1.6, zorder=3)
        ax.annotate(PT[t], (x[t], y[t]), xytext=(11, -4), textcoords="offset points", color=COR[t], fontweight="bold", fontsize=12.5)
    for t in ("France", "Argentina", "Canada", "Colombia", "Germany", "England"):
        ax.annotate(PT[t], (x[t], y[t]), xytext=(7, 5), textcoords="offset points", color=FRACA, fontsize=9)
    ax.invert_yaxis(); ax.xaxis.set_major_formatter(VIRGULA); ax.yaxis.set_major_formatter(VIRGULA)
    ax.set_xlabel("chances criadas por 90 minutos (gols esperados)  →  melhor")
    ax.set_ylabel("chances cedidas por 90 minutos  ↑  melhor")
    ax.text(x.mean(), ax.get_ylim()[0], " média das 48", fontsize=8.5, color=FRACA, va="bottom")
    _titulo(fig, "No ataque, Brasil e Espanha ficaram perto; na defesa, não", "Cada ponto é uma das 48 seleções. "
            "Quanto mais para a direita e para cima, melhor. Sem contar pênaltis.", 0.95)
    return fig


def grafico_colocacao(v: pd.DataFrame, r: pd.DataFrame):
    nomes = list(r.columns)
    fig, ax = plt.subplots(figsize=(11, 6))
    for i, n in enumerate(nomes):
        b, e = r.loc["Brazil", n], r.loc["Spain", n]
        ax.plot([1, 48], [i, i], color="#EEF0F2", lw=5, solid_capstyle="round", zorder=0)
        ax.plot([b, e], [i, i], color="#C9CDD2", lw=2, zorder=1)
        for t, k in (("Brazil", b), ("Spain", e)):
            ax.scatter(k, i, s=330, color=COR[t], edgecolor="white", linewidth=1.5, zorder=3)
            ax.text(k, i, f"{k}º", color="white", ha="center", va="center", fontsize=8, fontweight="bold", zorder=4)
        c = 0 if n in ("Finalizações", "Passes", "Posse de bola") else 1
        c = 1 if n == "Finalizações" else 2 if "xG" in n or n == "Gols sofridos" else c
        s = "%" if n == "Posse de bola" else ""
        ax.text(50, i, v1(v.loc["Brazil", n], c) + s, color=COR["Brazil"], va="center", ha="left", fontsize=10, fontweight="bold")
        ax.text(55, i, v1(v.loc["Spain", n], c) + s, color=COR["Spain"], va="center", ha="left", fontsize=10, fontweight="bold")
    ax.text(50, -0.75, "Brasil", color=COR["Brazil"], fontsize=9.5); ax.text(55, -0.75, "Espanha", color=COR["Spain"], fontsize=9.5)
    ax.axhline(4.5, color="#DDE0E4", lw=1, xmax=0.99)
    ax.set_yticks(range(len(nomes)), nomes); ax.set_ylim(len(nomes) - 0.4, -1.1); ax.set_xlim(-0.5, 59.5)
    ax.set_xticks([1, 12, 24, 36, 48], ["1º (melhor)", "12º", "24º", "36º", "48º"]); ax.tick_params(length=0)
    ax.spines[["left", "bottom"]].set_visible(False)
    _titulo(fig, "A Espanha ficou na frente do Brasil em quase tudo, e a defesa foi a melhor da Copa",
            "Colocação entre as 48 seleções. À direita, o valor por 90 minutos (posse: média dos jogos). "
            "Nas linhas de baixo, sofrer menos é melhor.", 0.94)
    return fig


def grafico_notas(g: pd.DataFrame):
    fig, eixos = plt.subplots(1, 2, figsize=(12, 5.6), sharex=True, gridspec_kw={"wspace": 0.45})
    for ax, t in zip(eixos, ("Brazil", "Spain")):
        d = g[(g.time == t) & (g.minutos >= MIN_MINUTOS)].sort_values("nota", ascending=False).reset_index(drop=True)
        ax.hlines(d.index, 6, d.nota, color=CLARA[t], lw=3)
        ax.scatter(d.nota, d.index, s=75, color=COR[t], zorder=3)
        for i, r in d.iterrows():
            ax.text(r.nota + 0.06, i, v1(r.nota), va="center", fontsize=10, fontweight="bold")
        ax.set_yticks(d.index, d.jogador); ax.set_ylim(12.6, -0.6); ax.set_xlim(6, 8.5); ax.tick_params(length=0); ax.xaxis.set_major_formatter(VIRGULA)
        ax.set_title(f"{PT[t]}: {len(d)} jogadores", loc="left", color=COR[t], fontweight="bold", fontsize=12)
        ax.set_xlabel("nota média da API-Football (escala até 10)")
    _titulo(fig, "Vinícius Júnior teve a maior nota entre os dois times", f"Só quem jogou {MIN_MINUTOS} minutos ou mais. "
            "Média das notas, com peso pelos minutos de cada jogo. A escala começa em 6.", 0.99)
    return fig


QUESITOS = ["Gols + assistências", "Passes para finalização", "Dribles certos", "Desarmes + interceptações", "Duelos ganhos", "Passes certos"]


def grafico_lideres(g: pd.DataFrame, n: int = 5):
    d = g[g.time.isin(["Brazil", "Spain"]) & (g.minutos >= MIN_MINUTOS)]
    fig, eixos = plt.subplots(2, 3, figsize=(13, 6.6), gridspec_kw={"wspace": 0.62, "hspace": 0.42})
    for ax, q in zip(eixos.flat, QUESITOS):
        k = d.nlargest(n, q).reset_index(drop=True)
        ax.barh(k.index, k[q], 0.62, color=[COR[t] for t in k.time])
        for i, r in k.iterrows():
            ax.text(r[q] + k[q].max() * 0.025, i, v1(r[q], 1 if k[q].max() > 3 else 2), va="center", fontsize=9.5, fontweight="bold")
        ax.set_yticks(k.index, k.jogador, fontsize=9.5); ax.invert_yaxis(); ax.set_xlim(0, k[q].max() * 1.18)
        ax.set_xticks([]); ax.spines["bottom"].set_visible(False); ax.tick_params(length=0)
        ax.set_title(q, loc="left", fontsize=11, fontweight="bold")
    fig.legend(handles=[Patch(color=COR[t], label=PT[t]) for t in ("Brazil", "Spain")], frameon=False, ncol=2,
               loc="upper right", bbox_to_anchor=(0.9, 1.03))
    _titulo(fig, "Os cinco melhores de cada quesito, juntando os dois times", f"Valores por 90 minutos em campo. Só quem jogou {MIN_MINUTOS} minutos ou mais.", 0.99)
    return fig
