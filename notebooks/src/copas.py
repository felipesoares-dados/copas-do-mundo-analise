"""Contas e gráficos do estudo das Copas do Mundo (dados: API-Football; xG de 2018 e 2022: StatsBomb).

Regra do estudo: cada time e cada jogador é comparado só com os da mesma Copa. "Supera 80%" quer dizer melhor que 80 em cada
100 da mesma Copa (e, para jogadores, da mesma função). A escala é virada quando menos é melhor: para fora é sempre melhor.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle
from matplotlib.ticker import FuncFormatter

RAIZ = Path(__file__).resolve().parents[2]
DADOS, IMAGENS = RAIZ / "dados" / "tratados", RAIZ / "imagens"
AZUL, LARANJA, VERMELHO, CINZA = "#1F5FBF", "#E8710A", "#C60B1E", "#B4B8BD"
TINTA, FRACA, GRADE, FUNDO = "#1F2933", "#6B7280", "#DDE0E4", "#F1F4F8"
PENALTI = 0.79                          # valor aproximado de um pênalti em gols esperados
MIN_MINUTOS = 180                       # equivale a dois jogos completos
COPAS = (2018, 2022, 2026)              # as que têm estatística
VIRGULA = FuncFormatter(lambda x, _: f"{x:g}".replace(".", ","))
plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#C9CDD2", "axes.labelcolor": FRACA, "xtick.color": FRACA, "ytick.color": TINTA, "text.color": TINTA,
                     "figure.facecolor": "white"})

PT = {"Algeria": "Argélia", "Argentina": "Argentina", "Australia": "Austrália", "Austria": "Áustria", "Belgium": "Bélgica",
      "Bosnia & Herzegovina": "Bósnia", "Brazil": "Brasil", "Cameroon": "Camarões", "Canada": "Canadá", "Cape Verde Islands": "Cabo Verde",
      "Chile": "Chile", "Colombia": "Colômbia", "Congo DR": "RD Congo", "Costa Rica": "Costa Rica", "Croatia": "Croácia", "Curaçao": "Curaçao",
      "Czech Republic": "Tchéquia", "Denmark": "Dinamarca", "Ecuador": "Equador", "Egypt": "Egito", "England": "Inglaterra", "France": "França",
      "Germany": "Alemanha", "Ghana": "Gana", "Greece": "Grécia", "Haiti": "Haiti", "Honduras": "Honduras", "Iceland": "Islândia", "Iran": "Irã",
      "Iraq": "Iraque", "Italy": "Itália", "Ivory Coast": "Costa do Marfim", "Japan": "Japão", "Jordan": "Jordânia", "Mexico": "México",
      "Morocco": "Marrocos", "Netherlands": "Holanda", "New Zealand": "Nova Zelândia", "Nigeria": "Nigéria", "North Korea": "Coreia do Norte",
      "Norway": "Noruega", "Panama": "Panamá", "Paraguay": "Paraguai", "Peru": "Peru", "Poland": "Polônia", "Portugal": "Portugal",
      "Qatar": "Catar", "Russia": "Rússia", "Saudi Arabia": "Arábia Saudita", "Scotland": "Escócia", "Senegal": "Senegal", "Serbia": "Sérvia",
      "Slovakia": "Eslováquia", "Slovenia": "Eslovênia", "South Africa": "África do Sul", "South Korea": "Coreia do Sul", "Spain": "Espanha",
      "Sweden": "Suécia", "Switzerland": "Suíça", "Tunisia": "Tunísia", "Türkiye": "Turquia", "USA": "Estados Unidos", "Uruguay": "Uruguai",
      "Uzbekistan": "Uzbequistão", "Wales": "País de Gales"}


def ler() -> dict:
    d = {n: pd.read_parquet(DADOS / f"{n}.parquet") for n in ("jogos", "times", "jogadores", "gols", "escalacoes", "xg_statsbomb", "funcoes_statsbomb")}
    for df in d.values():                                # texto comum: evita surpresa com categorias nas junções
        for c in df.select_dtypes("category").columns:
            df[c] = df[c].astype(object).where(df[c].notna(), None)
        for c in ("time", "casa", "fora", "adversario"):
            if c in df:
                assert df[c].isin(PT).all(), c
                df[c] = df[c].map(PT)
    return d


# ------------------------------------------------------------------------------------------------------------ seleções
def lados(d: dict) -> pd.DataFrame:
    """Uma linha por time em cada jogo das cinco Copas, com o placar visto por ele."""
    j, pares = d["jogos"], []
    for eu, ele in (("casa", "fora"), ("fora", "casa")):
        pares.append(pd.DataFrame({"copa": j.copa, "jogo": j.jogo, "data": j.data, "fase": j.fase, "duracao": j.duracao, "time": j[eu], "adversario": j[ele],
                                   "gols": j[f"gols_{eu}"], "gols_sofridos": j[f"gols_{ele}"],
                                   "pen": j[f"penaltis_{eu}"], "pen_adv": j[f"penaltis_{ele}"]}))
    return pd.concat(pares, ignore_index=True).astype({"gols": int, "gols_sofridos": int, "duracao": int, "copa": int}).sort_values(["copa", "data", "jogo"], ignore_index=True)


def por_jogo(d: dict) -> pd.DataFrame:
    """Junta placar, estatísticas, gols esperados e números do adversário (final _adv). Só 2018, 2022 e 2026."""
    t = d["times"].astype({c: "float64" for c in d["times"].select_dtypes("number").columns if c not in ("copa", "jogo")})
    p = d["jogadores"].groupby(["jogo", "time"])[["duelos", "duelos_ganhos", "dribles", "dribles_certos"]].sum().reset_index()
    base = lados(d)
    o = base[base.copa.isin(COPAS)].merge(t.drop(columns="copa"), on=["jogo", "time"], validate="one_to_one").merge(p, on=["jogo", "time"], validate="one_to_one")
    sb = d["xg_statsbomb"].rename(columns={"xg": "xg_sb"})
    o["encontro"] = o.sort_values("data").groupby(["copa", "time", "adversario"]).cumcount() + 1      # houve pares que jogaram duas vezes
    o = o.merge(sb, on=["copa", "time", "adversario", "encontro"], how="left", validate="one_to_one")
    assert len(o) == 464 and o.xg_sb.notna().sum() == 256
    o["xg_sem"] = o.xg_sem_penalti.astype(float).fillna(o.xg - PENALTI * o.penaltis)
    o["xg"] = o.xg.fillna(o.xg_sb.astype(float))
    adv = o[["jogo", "time", "xg", "xg_sem", "finalizacoes", "no_alvo", "posse"]]
    o = o.merge(adv, left_on=["jogo", "adversario"], right_on=["jogo", "time"], suffixes=("", "_adv"), validate="one_to_one")
    return o.drop(columns=["time_adv", "xg_sb", "xg_sem_penalti"]).sort_values(["copa", "data", "jogo"]).reset_index(drop=True)


# nome: (coluna, conta, maior é melhor, casas)
M_TIMES = {
    "Gols": ("gols", "90", True, 2), "Chances criadas (xG)": ("xg_sem", "90", True, 2), "Finalizações": ("finalizacoes", "90", True, 1),
    "Finalizações no alvo": ("no_alvo", "90", True, 1), "Posse de bola": ("posse", "media", True, 0), "Passes": ("passes", "90", True, 0),
    "% de passes certos": ("passes_certos/passes", "pct", True, 0), "Dribles certos": ("dribles_certos", "90", True, 1),
    "% de duelos ganhos": ("duelos_ganhos/duelos", "pct", True, 0), "Faltas cometidas": ("faltas", "90", False, 1),
    "Finalizações sofridas": ("finalizacoes_adv", "90", False, 1), "Chances cedidas (xG)": ("xg_sem_adv", "90", False, 2),
    "Gols sofridos": ("gols_sofridos", "90", False, 2)}
M_LINHA = {
    "Gols": ("gols", "90", True, 2), "Finalizações": ("finalizacoes", "90", True, 1), "Assistências": ("assistencias", "90", True, 2),
    "Passes para finalização": ("passes_finalizacao", "90", True, 1), "Passes": ("passes", "90", True, 0),
    "% de passes certos": ("passes_certos/passes", "pct", True, 0), "Dribles tentados": ("dribles", "90", True, 1),
    "% de dribles certos": ("dribles_certos/dribles", "pct", True, 0), "Faltas sofridas": ("faltas_sofridas", "90", True, 1),
    "Duelos disputados": ("duelos", "90", True, 1), "% de duelos ganhos": ("duelos_ganhos/duelos", "pct", True, 0),
    "Desarmes": ("desarmes", "90", True, 1), "Interceptações": ("interceptacoes", "90", True, 1), "Bloqueios": ("bloqueios", "90", True, 1),
    "Foi driblado": ("foi_driblado", "90", False, 1), "Faltas cometidas": ("faltas_cometidas", "90", False, 1), "Nota média": ("nota", "nota", True, 2)}
M_GOLEIRO = {
    "Defesas": ("defesas", "90", True, 1), "% de chutes defendidos": ("defesas/chutes_no_gol", "pct", True, 0),
    "Gols sofridos": ("gols_sofridos", "90", False, 2), "Passes": ("passes", "90", True, 0),
    "% de passes certos": ("passes_certos/passes", "pct", True, 0), "Nota média": ("nota", "nota", True, 2)}


def _valores(s: pd.DataFrame, minutos: pd.Series, metricas: dict, medias: pd.DataFrame | None = None) -> pd.DataFrame:
    v = {}
    for nome, (col, conta, _, _) in metricas.items():
        if conta == "90":
            v[nome] = s[col] * 90 / minutos
        elif conta == "pct":
            a, b = col.split("/")
            v[nome] = 100 * s[a] / s[b].where(s[b] > 0)
        else:
            v[nome] = (medias if conta == "media" else s)[col]
    return pd.DataFrame(v)


def _supera(v: pd.DataFrame, grupo, metricas: dict) -> pd.DataFrame:
    """De cada 100 do mesmo grupo, quantos a linha supera (empate conta metade). O próprio não entra na conta."""
    saida = {}
    for nome in metricas:
        g = v[nome].groupby(grupo)
        r = g.rank(method="average", ascending=metricas[nome][2])
        saida[nome] = 100 * (r - 1) / (g.transform("count") - 1)
    return pd.DataFrame(saida)


def selecoes(o: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(valores, quanto supera), com índice (copa, time)."""
    g = o.groupby(["copa", "time"])
    s = g.sum(numeric_only=True)
    v = _valores(s, s.duracao, M_TIMES, g.mean(numeric_only=True))
    v.insert(0, "Jogos", g.size())
    return v, _supera(v, v.index.get_level_values("copa"), M_TIMES)


def contra_o_normal(o: pd.DataFrame, copa: int) -> pd.DataFrame:
    """Chances de cada time divididas pelo que os mesmos adversários criaram e cederam nos outros jogos deles (1 = normal)."""
    o, linhas = o[o.copa == copa], {}
    for t, jogos in o.groupby("time"):
        criaria = cederia = 0.0
        for r in jogos.itertuples():
            outros = o[(o.time == r.adversario) & (o.jogo != r.jogo)]
            criaria += outros.xg_sem_adv.sum() / outros.duracao.sum() * r.duracao
            cederia += outros.xg_sem.sum() / outros.duracao.sum() * r.duracao
        linhas[t] = {"criou": jogos.xg_sem.sum() / criaria, "cedeu": jogos.xg_sem_adv.sum() / cederia}
    n = pd.DataFrame(linhas).T
    return n.assign(lugar_criou=n.criou.rank(ascending=False).astype(int), lugar_cedeu=n.cedeu.rank().astype(int))


# ----------------------------------------------------------------------------------------------------------- jogadores
FUNCOES = ["Goleiro", "Zagueiro", "Lateral", "Meio-campista", "Ponta", "Centroavante"]
PLURAL = {"Goleiro": "goleiros", "Zagueiro": "zagueiros", "Lateral": "laterais", "Meio-campista": "meio-campistas", "Ponta": "pontas",
          "Centroavante": "centroavantes"}


def _funcao(formacao: str, lugar: str) -> str | None:
    """Lugar no desenho tático ("linha:coluna") vira função. Ex.: 4-2-3-1, linha 4, coluna 1 = Ponta."""
    if not formacao or not lugar:
        return None
    linhas = [1] + [int(x) for x in formacao.split("-")]
    lin, col = (int(x) for x in lugar.split(":"))
    if lin == 1:
        return "Goleiro"
    n = linhas[lin - 1]
    ponta = col in (1, n) and n >= 3
    if lin == 2:
        return "Lateral" if ponta and n >= 4 else "Zagueiro"
    if lin == len(linhas):
        return "Ponta" if ponta else "Centroavante"
    if linhas[1] == 3 and ponta and n >= 4:
        return "Lateral"                                  # ala de time com três zagueiros
    ultima_do_meio = lin == len(linhas) - 1
    if ultima_do_meio and ((n == 3 and len(linhas) >= 5) or n >= 4) and ponta:
        return "Ponta"
    if ultima_do_meio and linhas[1] == 3 and n == 2 and linhas[-1] == 1 and len(linhas) >= 5:
        return "Ponta"                                    # os dois de trás do centroavante no 3-4-2-1
    return "Meio-campista"


def jogadores(d: dict) -> pd.DataFrame:
    """Uma linha por jogador em cada Copa: minutos, função mais jogada, somas, valores e quanto supera."""
    p = d["jogadores"].copy()
    num = [c for c in p.select_dtypes("number").columns if c not in ("copa", "jogo", "id", "camisa", "nota")]
    p[num] = p[num].astype("float64")
    p["chutes_no_gol"] = p.defesas + p.gols_sofridos
    p["peso"], p["nota_x"] = p.minutos.where(p.nota.notna()), p.nota * p.minutos
    s = p.groupby(["copa", "id"])[num + ["chutes_no_gol", "peso", "nota_x"]].sum()
    s["nota"] = s.nota_x / s.peso.where(s.peso > 0)
    base = p.groupby(["copa", "id"]).agg(jogador=("jogador", "last"), time=("time", "last"), jogos=("jogo", "size"))
    # função em 2018 e 2022: a da StatsBomb, ligada pela camisa. Em 2026: a mais jogada no desenho tático da API, em minutos
    e = d["escalacoes"].merge(p[["jogo", "id", "minutos"]], on=["jogo", "id"])
    e["funcao"] = [_funcao(f, l) for f, l in zip(e.formacao, e.lugar)]
    f = e.dropna(subset="funcao").groupby(["copa", "id", "funcao"]).minutos.sum().reset_index().sort_values("minutos").groupby(["copa", "id"]).funcao.last()
    geral = p.sort_values("minutos").groupby(["copa", "id"]).posicao.last().map({"G": "Goleiro", "D": "Zagueiro", "M": "Meio-campista", "F": "Centroavante"})
    camisa = p.groupby(["copa", "id"]).agg(time=("time", "last"), camisa=("camisa", "last")).reset_index().astype({"camisa": int})
    sb = camisa.merge(p.groupby(["copa", "id"]).jogador.last().reset_index()).merge(d["funcoes_statsbomb"], on=["copa", "time", "camisa"], how="left")
    repetida = sb.duplicated(["copa", "time", "camisa"], keep=False)      # a API trocou a camisa de dois senegaleses em 2018: aí o nome decide
    mesmo = [bool(set(_sem_acento(a).split()) & set(_sem_acento(str(b)).split())) for a, b in zip(sb.jogador, sb.nome_sb)]
    sb.loc[repetida & ~pd.Series(mesmo, index=sb.index), "funcao"] = None
    sb = sb.set_index(["copa", "id"]).funcao
    base["funcao_desenho"] = f.reindex(base.index)        # guardada para medir o acerto do desenho em 2022
    base["funcao"] = sb.reindex(base.index).fillna(base.funcao_desenho.where(base.index.get_level_values("copa") > 2018)).fillna(geral)
    base["minutos"] = s.minutos
    vl, vg = _valores(s, s.minutos, M_LINHA), _valores(s, s.minutos, M_GOLEIRO)
    v = vl.where(base.funcao != "Goleiro", vg.reindex(columns=vl.columns))
    for c in ("Defesas", "% de chutes defendidos", "Gols sofridos"):
        v[c] = vg[c].where(base.funcao == "Goleiro")
    r = base.join(v)
    vale = r.minutos >= MIN_MINUTOS
    metricas = M_LINHA | {k: M_GOLEIRO[k] for k in ("Defesas", "% de chutes defendidos", "Gols sofridos")}
    q = r[vale]
    sup = _supera(q[list(metricas)], [q.index.get_level_values("copa"), q.funcao], metricas)
    r = r.join(sup.add_prefix("sup "))
    r["total_gols"], r["total_assistencias"] = s.gols.astype(int), s.assistencias.astype(int)
    r["n_grupo"] = q.groupby([q.index.get_level_values("copa"), "funcao"]).jogador.transform("size")
    return r.reset_index()


def _sem_acento(x: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", x.lower()) if not unicodedata.combining(c))


def achar(j: pd.DataFrame, nome: str, copa: int) -> pd.Series:
    """O jogador daquela Copa pelo pedaço do nome; se houver mais de um, avisa quais são."""
    q = j[(j.copa == copa) & j.jogador.map(_sem_acento).str.contains(_sem_acento(nome), regex=False)]
    exato = q[q.jogador.map(_sem_acento) == _sem_acento(nome)]
    q = exato if len(exato) else q
    if len(q) != 1:
        raise ValueError(f"'{nome}' em {copa}: " + ("ninguém com esse nome" if q.empty else "mais de um: " + ", ".join(f"{a} ({b})" for a, b in zip(q.jogador, q.time))))
    return q.iloc[0]


# ------------------------------------------------------------------------------------------------------------ gráficos
def num(x, casas=2, sinal="") -> str:
    return "sem dado" if pd.isna(x) else f"{x:.{casas}f}".replace(".", ",") + sinal


def _folha(titulo: str, sub: str, w=14.4, h=9.0):
    """Página no estilo da apresentação: faixa azul, título, subtítulo."""
    fig = plt.figure(figsize=(w, h))
    fig.add_artist(Rectangle((0, 1 - 0.13 / h), 1, 0.13 / h, color=AZUL, transform=fig.transFigure))
    fig.text(0.04, 1 - 0.68 / h, titulo, fontsize=21, fontweight="bold", va="center")
    fig.text(0.04, 1 - 1.13 / h, sub, fontsize=11.5, color=FRACA, va="center")
    return fig


def _resumo(fig, texto: str, y=0.075, h=0.07):
    fig.add_artist(Rectangle((0.04, y), 0.92, h, color=FUNDO, transform=fig.transFigure))
    fig.text(0.055, y + h / 2, texto, fontsize=12, va="center", linespacing=1.45)


def _quebra(r: str) -> str:
    return {"Chances criadas (xG)": "Chances criadas\n(xG)", "Finalizações no alvo": "Finalizações\nno alvo", "% de passes certos": "% de passes\ncertos",
            "% de duelos ganhos": "% de duelos\nganhos", "Faltas cometidas": "Faltas cometidas\n(menos é melhor)", "Passes para finalização": "Passes para\nfinalização",
            "Finalizações sofridas": "Finalizações sofridas\n(menos é melhor)", "Chances cedidas (xG)": "Chances cedidas\n(menos é melhor)",
            "Gols sofridos": "Gols sofridos\n(menos é melhor)", "Foi driblado": "Foi driblado\n(menos é melhor)", "% de dribles certos": "% de dribles\ncertos",
            "% de chutes defendidos": "% de chutes\ndefendidos", "Duelos disputados": "Duelos\ndisputados", "Faltas sofridas": "Faltas\nsofridas"}.get(r, r)


# No gráfico de área, para fora é sempre melhor: onde menos é melhor, o nome da ponta já diz isso ("sofre poucos gols").
_BOM = {"Faltas cometidas": "Comete\npoucas faltas", "Finalizações sofridas": "Sofre poucas\nfinalizações", "Chances cedidas (xG)": "Cede poucas\nchances",
        "Gols sofridos": "Sofre\npoucos gols", "Foi driblado": "É pouco\ndriblado"}
_CURTO = _BOM | {"Chances criadas (xG)": "Chances\ncriadas", "Posse de bola": "Posse\nde bola"}


def radar(ax, rotulos, series, fonte=10.5, escala=True, curto=False):
    """series: lista de (valores 0 a 100, cor, marcador). Desenhado em eixos comuns, sem depender de outra biblioteca."""
    n = len(rotulos)
    ang = np.pi / 2 - 2 * np.pi * np.arange(n) / n
    c, s = np.cos(ang), np.sin(ang)
    volta = np.linspace(0, 2 * np.pi, 200)
    for r in (25, 50, 75, 100):
        ax.plot(r * np.cos(volta), r * np.sin(volta), color="#AEB4BB" if r == 50 else GRADE, lw=1.1, ls="--" if r == 50 else "-", zorder=1)
    for a, b in zip(c, s):
        ax.plot([0, 100 * a], [0, 100 * b], color=GRADE, lw=1, zorder=1)
    for v, cor, mk in series:
        v = np.nan_to_num(np.asarray(v, float))
        x, y = np.append(v * c, v[0] * c[0]), np.append(v * s, v[0] * s[0])
        ax.fill(x, y, color=cor, alpha=0.22, zorder=2)
        ax.plot(x, y, color=cor, lw=2.2, zorder=3, marker=mk, ms=6.5, mec="white", mew=0.9)
    if escala:
        for r in (25, 50, 75, 100):
            t = np.pi / 2 - np.pi / n
            ax.text(r * np.cos(t), r * np.sin(t), r, fontsize=8, color=FRACA, ha="center", va="center", zorder=4,
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.6, alpha=0.75))
    for a, b, r in zip(c, s, rotulos):
        ax.text(108 * a, 108 * b, (_CURTO if curto else _BOM).get(r, _quebra(r)), fontsize=fonte, ha="center" if abs(a) < 0.2 else "left" if a > 0 else "right",
                va="bottom" if b > 0.95 else "top" if b < -0.95 else "center", linespacing=1.1)
    ax.set_xlim(-165 if curto else -150, 165 if curto else 150); ax.set_ylim(-122, 122); ax.set_aspect("equal"); ax.axis("off")


def comparar(titulo, sub, nomes, supera, valores, metricas, cores=(AZUL, LARANJA), quem="seleções", rodape="", aviso="", curtos=None, margem=10, raros=(), mesmo_grupo=True):
    """Gráfico de área à esquerda; à direita, quem vai melhor em cada item, com a % que supera e o número real."""
    a, b = nomes
    ca, cb = curtos or (a.split()[0], b.split()[0])
    fig = _folha(titulo, sub)
    ax = fig.add_axes([0.02, 0.16, 0.53, 0.65])
    itens = list(metricas)
    va, vb = supera
    radar(ax, itens, [([va[m] for m in itens], cores[0], "o"), ([vb[m] for m in itens], cores[1], "D")])
    fig.legend(handles=[Line2D([], [], color=c, marker=k, ms=8, lw=2.2, label=n) for n, c, k in zip(nomes, cores, "oD")], loc="upper left",
               bbox_to_anchor=(0.032, 0.862), frameon=False, fontsize=12.5, ncol=2, columnspacing=2)
    dif = pd.Series({m: va[m] - vb[m] for m in itens})
    anos = ca.isdigit()                                    # mesma seleção ou jogador em duas Copas
    blocos = [(f"Melhor em {ca}" if anos else f"{ca} vai melhor", [m for m in itens if dif[m] >= margem], cores[0]), (f"Melhor em {cb}" if anos else f"{cb} vai melhor", [m for m in itens if dif[m] <= -margem], cores[1]),
              (f"Parecidos (menos de {margem} pontos)", [m for m in itens if not abs(dif[m]) >= margem], TINTA)]
    x0, xa, xb, y = 0.60, 0.845, 0.955, 0.835
    fig.text(x0, y, "Quem vai melhor em cada item", fontsize=13.5, fontweight="bold")
    fig.text(x0, y - 0.025, (f"Número por 90 minutos (ou em %). Em cinza: de cada 100 {quem}, {'quantas' if quem == 'seleções' else 'quantos'} supera." if mesmo_grupo else
             "Quantos supera em cada 100 comparados. Em cinza: o número por 90 min."), fontsize=9.6, color=FRACA)
    y -= 0.062
    fig.text(xa, y, ca, fontsize=12, fontweight="bold", color=cores[0], ha="right"); fig.text(xb, y, cb, fontsize=12, fontweight="bold", color=cores[1], ha="right")
    linhas = sum(len(m) for _, m, _ in blocos) + 1.25 * sum(bool(m) for _, m, _ in blocos)
    passo = min(0.031, 0.60 / linhas)
    for nome, ms, cor in blocos:
        if not ms:
            continue
        y -= passo * 1.12
        fig.text(x0, y, nome, fontsize=11.5, fontweight="bold", color=cor)
        for m in ms:
            y -= passo
            _, conta, maior, casas = metricas[m]
            s = "%" if conta in ("pct", "media") else ""
            nome_m = m.replace(" (xG)", "") if mesmo_grupo or maior else _BOM[m].replace("\n", " ")
            rotulo = fig.text(x0, y, nome_m, fontsize=10.8)
            if not maior and mesmo_grupo:
                fim = rotulo.get_window_extent(fig.canvas.get_renderer()).x1 / fig.bbox.width
                fig.text(fim + 0.005, y, "menos é melhor", fontsize=8.4, color=FRACA, style="italic")
            for x, sup, val, venceu in ((xa, va[m], valores[0][m], dif[m] >= margem), (xb, vb[m], valores[1][m], dif[m] <= -margem)):
                peso = "bold" if venceu else "normal"
                if mesmo_grupo:                              # mesma régua: o número de verdade na frente
                    fig.text(x - 0.062, y, num(val, casas, s), fontsize=11.4, ha="right", fontweight=peso)
                    fig.text(x, y, f"supera {num(sup, 0)}", fontsize=9.4, ha="right", color=FRACA)
                else:                                        # Copas ou funções diferentes: só a posição se compara
                    fig.text(x - 0.042, y, f"supera {num(sup, 0)}", fontsize=10.8, ha="right", fontweight=peso)
                    fig.text(x, y, num(val, casas, s), fontsize=9.4, ha="right", color=FRACA)
        y -= passo * 0.18
    frases = []
    for n, (_, ms, _), sinal in zip((ca, cb), blocos, (1, -1)):
        top = sorted([m for m in ms if m not in raros], key=lambda m: -sinal * dif[m])[:3]
        nomes_top = [("menos " + m[0].lower() + m[1:] if not metricas[m][2] and m != "Foi driblado" else "ser menos driblado" if m == "Foi driblado" else m if m[0] == "%" else m[0].lower() + m[1:]).replace(" (xG)", "") for m in top]
        frases.append((f"Em {n} foi melhor" if anos else f"{n} vai melhor") + f" em {len(ms)} de {len(itens)} itens" + (f"; maior{'es' if len(top) > 1 else ''} vantage{'ns' if len(top) > 1 else 'm'}: {', '.join(nomes_top)}." if top else "."))
    txt = "\n".join(frases)
    _resumo(fig, txt + (f"\n{aviso}" if aviso else ""), y=0.066, h=0.088 if aviso else 0.07)
    fig.text(0.04, 0.018, "Para fora é sempre melhor; o círculo tracejado é o meio da lista (50). Compare ponta por ponta: o tamanho da área não é uma nota.\n" + rodape,
             fontsize=9.3, color=FRACA)
    return fig


FONTE = "Fonte: API-Football; xG de 2018 e 2022: StatsBomb."


def comparar_selecoes(v, r, a: tuple, b: tuple, cores=None, aviso=""):
    """a e b: (seleção, copa)."""
    (ta, ca), (tb, cb) = a, b
    for t, c in (a, b):
        if (c, t) not in v.index:
            raise ValueError(f"{t} não tem dados na Copa de {c}. Opções: {', '.join(sorted(v.loc[c].index))}")
    cores = cores or (AZUL, LARANJA)
    mesmo = ta == tb
    if ca != cb and not aviso:
        aviso = "Cada uma é medida na própria Copa: por isso, um número menor pode superar mais gente."
    na, nb = (f"{t} {c}" if ca != cb else t for t, c in (a, b))
    n = {c: len(v.loc[c]) for c in (ca, cb)}
    sub = (f"Copa de {ca}, comparados com as {n[ca]} seleções. Jogos: {ta} {v.loc[(ca, ta), 'Jogos']:.0f}, {tb} {v.loc[(cb, tb), 'Jogos']:.0f}." if ca == cb else
           f"Cada seleção comparada com as da própria Copa: {n[ca]} em {ca} e {n[cb]} em {cb}.") + " Chances (xG) sem contar pênaltis."
    return comparar(f"{na} x {nb}", sub, (na, nb), (r.loc[(ca, ta)], r.loc[(cb, tb)]), (v.loc[(ca, ta)], v.loc[(cb, tb)]), M_TIMES, cores,
                    curtos=(str(ca), str(cb)) if mesmo else (ta, tb), mesmo_grupo=ca == cb, rodape=FONTE, aviso=aviso)


def comparar_jogadores(j, a: tuple, b: tuple, cores=(AZUL, LARANJA), aviso=""):
    """a e b: (nome, copa)."""
    x, y = achar(j, *a), achar(j, *b)
    for r in (x, y):
        if r.minutos < MIN_MINUTOS:
            raise ValueError(f"{r.jogador} jogou {r.minutos:.0f} minutos em {r.copa}; o mínimo para comparar é {MIN_MINUTOS}.")
    if (x.funcao == "Goleiro") != (y.funcao == "Goleiro"):
        raise ValueError("Goleiro só pode ser comparado com goleiro.")
    met = M_GOLEIRO if x.funcao == "Goleiro" else M_LINHA
    mesmo, copas = x.id == y.id, x.copa != y.copa
    na, nb = (f"{r.jogador} {r.copa}" if copas else r.jogador for r in (x, y))
    quem = PLURAL[x.funcao] if x.funcao == y.funcao else "jogadores da mesma função"
    sub = "   |   ".join(f"{r.jogador}, {r.time} {r.copa}: {r.funcao.lower()}, {r.jogos} jogos, {r.minutos:.0f} min, " + ((lambda g: f"{g} gol{'s' if g != 1 else ''} sofrido{'s' if g != 1 else ''}")(round(r['Gols sofridos'] * r.minutos / 90)) if r.funcao == "Goleiro" else f"{r.total_gols} gol{'s' if r.total_gols != 1 else ''}") for r in (x, y))
    refs = sorted({(r.copa, r.funcao, int(r.n_grupo)) for _, r in pd.DataFrame([x, y]).iterrows()})
    rod = "Comparados com " + " e ".join(f"os {n} {PLURAL[f]} de {c}" for c, f, n in refs) + f" com {MIN_MINUTOS} min ou mais. API-Football."
    curto = lambda r: str(r.copa) if mesmo else ("Vini" if "Vinícius Jú" in r.jogador else r.jogador.split()[-1] if len(r.jogador.split()) > 1 and r.jogador.split()[-1] not in ("Júnior", "Jr") else r.jogador.split()[0])
    sup = [{m: r["sup " + m] for m in met} for r in (x, y)]
    if x.funcao != y.funcao and not aviso:
        aviso = f"Funções diferentes: cada um é medido contra a própria ({x.funcao.lower()} e {y.funcao.lower()}). Um número menor pode superar mais gente."
    if x.copa != y.copa and not aviso:
        aviso = "Cada um é medido na própria Copa: por isso, um número menor pode superar mais gente."
    return comparar(f"{na} x {nb}", sub, (na, nb), sup, (x, y), met, cores, quem=quem, mesmo_grupo=x.copa == y.copa and x.funcao == y.funcao, raros=("Bloqueios", "Interceptações") if x.funcao in ("Ponta", "Centroavante") else (), curtos=(curto(x), curto(y)), rodape=rod, aviso=aviso)


def mapa(v: pd.DataFrame, copa: int, destaque: dict):
    d = v.loc[copa]
    x, y = d["Chances criadas (xG)"], d["Chances cedidas (xG)"]
    fig = _folha(f"Quem criou mais e quem cedeu menos na Copa de {copa}", f"Cada ponto é uma das {len(d)} seleções. Mais para a direita: criou mais chances. Mais para cima: cedeu menos. Sem contar pênaltis.")
    ax = fig.add_axes([0.075, 0.12, 0.885, 0.70])
    ax.axvline(x.median(), color="#AEB4BB", lw=1.1, ls="--", zorder=0); ax.axhline(y.median(), color="#AEB4BB", lw=1.1, ls="--", zorder=0)
    ax.scatter(x, y, s=80, color=CINZA, edgecolor="white", linewidth=1.3)
    for t, cor in destaque.items():
        ax.scatter(x[t], y[t], s=230, color=cor, edgecolor="white", linewidth=1.8, zorder=3)
        ax.annotate(t, (x[t], y[t]), xytext=(13, -5), textcoords="offset points", color=cor, fontweight="bold", fontsize=15)
    ax.set_xlim(max(0, x.min() - 0.12), x.max() + 0.22); ax.set_ylim(y.max() + 0.12, max(0, y.min() - 0.15))
    cantos = dict(fontsize=11, color=FRACA, style="italic", transform=ax.transAxes)
    ax.text(0.995, 0.985, "cria muito e cede pouco", ha="right", va="top", **cantos); ax.text(0.005, 0.985, "cria pouco e cede pouco", va="top", **cantos)
    ax.text(0.995, 0.015, "cria muito e cede muito", ha="right", **cantos); ax.text(0.005, 0.015, "cria pouco e cede muito", **cantos)
    ax.xaxis.set_major_formatter(VIRGULA); ax.yaxis.set_major_formatter(VIRGULA)
    ax.set_xlabel("chances criadas por 90 minutos, em gols esperados  →  melhor"); ax.set_ylabel("chances cedidas por 90 minutos  →  melhor para cima")
    # nome em todos os pontos em que couber sem encostar em outro nome ou ponto; os de fora do miolo têm preferência
    from matplotlib.transforms import Bbox
    fig.canvas.draw()
    rd = fig.canvas.get_renderer()
    pontos = {t: ax.transData.transform((x[t], y[t])) for t in d.index}
    ocupado = [Bbox.from_extents(px - 6, py - 6, px + 6, py + 6) for px, py in pontos.values()] + [a.get_window_extent(rd) for a in ax.texts]
    longe = ((x - x.median()).abs() / x.std() + (y - y.median()).abs() / y.std()).sort_values(ascending=False)
    for t in [t for t in longe.index if t not in destaque]:
        for dx, dy, ha, va in ((9, 0, "left", "center"), (-9, 0, "right", "center"), (0, 8, "center", "bottom"), (0, -8, "center", "top")):
            a = ax.annotate(t, (x[t], y[t]), xytext=(dx, dy), textcoords="offset points", ha=ha, va=va, color=FRACA, fontsize=10)
            cx = a.get_window_extent(rd)
            if not any(cx.overlaps(o) for o in ocupado):
                ocupado.append(cx)
                break
            a.remove()
    fig.text(0.04, 0.03, "Linhas tracejadas: o meio da lista. " + FONTE, fontsize=9.3, color=FRACA)
    return fig


def tabela_calor(r: pd.DataFrame, v: pd.DataFrame, copa: int, times: list[str], titulo: str, sub: str, marca=None):
    """Quanto cada seleção supera, em cores: azul = perto do topo; laranja = perto do fim; claro = no meio."""
    from matplotlib.colors import LinearSegmentedColormap
    mapa_cor = LinearSegmentedColormap.from_list("lb", ["#D9650A", "#F6C9A0", "#F2F3F5", "#A9C3EA", "#1F5FBF"])
    itens = list(M_TIMES)
    fig = _folha(titulo, sub)
    ax = fig.add_axes([0.135, 0.10, 0.825, 0.67])
    for i, t in enumerate(times):
        for k, m in enumerate(itens):
            s = r.loc[(copa, t), m]
            ax.add_patch(FancyBboxPatch((k + 0.05, i + 0.07), 0.90, 0.86, boxstyle="round,pad=0,rounding_size=0.09", color=mapa_cor(s / 100), lw=0))
            conta, casas = M_TIMES[m][1], M_TIMES[m][3]
            ax.text(k + 0.5, i + 0.5, num(v.loc[(copa, t), m], casas, "%" if conta in ("pct", "media") else ""), ha="center", va="center", fontsize=11.5,
                    color="white" if s > 86 or s < 8 else TINTA)
    ax.set_xlim(0, len(itens)); ax.set_ylim(len(times), 0)
    ax.set_yticks(np.arange(len(times)) + 0.5, times, fontsize=12.5); ax.tick_params(length=0)
    for lab, t in zip(ax.get_yticklabels(), times):
        if marca and t in marca:
            lab.set_color(marca[t]); lab.set_fontweight("bold")
    ax.set_xticks(np.arange(len(itens)) + 0.5, [_quebra(m).replace("Finalizações sofridas", "Finalizações\nsofridas").replace("(menos é melhor)", "(menos é\nmelhor)") for m in itens], fontsize=9.4, color=TINTA); ax.xaxis.tick_top()
    ax.spines[:].set_visible(False)
    leg = fig.add_axes([0.135, 0.045, 0.20, 0.018]); leg.imshow(np.linspace(0, 1, 200)[None], aspect="auto", cmap=mapa_cor); leg.axis("off")
    fig.text(0.128, 0.054, "pior da Copa", fontsize=9.5, ha="right", va="center", color=FRACA); fig.text(0.342, 0.054, "melhor da Copa", fontsize=9.5, va="center", color=FRACA)
    fig.text(0.96, 0.054, "Valores por 90 minutos. " + FONTE, fontsize=9.3, color=FRACA, ha="right", va="center")
    return fig


def campanhas(l: pd.DataFrame, time="Brasil"):
    """Todos os jogos do time nas cinco Copas, em quadros coloridos pelo resultado."""
    d = l[l.time == time].sort_values(["copa", "data"])
    fig = _folha(f"{time}: os {len(d)} jogos nas últimas cinco Copas", "Cada quadro é um jogo, com o placar do Brasil primeiro. Entre parênteses, a disputa de pênaltis.")
    ax = fig.add_axes([0.04, 0.10, 0.92, 0.735])
    cores = {"V": AZUL, "E": "#C3C8CE", "D": LARANJA}
    copas = sorted(d.copa.unique())
    for i, c in enumerate(copas):
        g = d[d.copa == c].reset_index(drop=True)
        ax.text(0, i + 0.36, c, fontsize=20, fontweight="bold", va="center")
        s, sf = g.gols.sum(), g.gols_sofridos.sum()
        ax.text(0, i + 0.64, f"{s} gols feitos, {sf} sofridos", fontsize=10, color=FRACA, va="center")
        for k, r in g.iterrows():
            res = "V" if r.gols > r.gols_sofridos else "D" if r.gols < r.gols_sofridos else "E"
            x = 1.55 + k * 1.22
            ax.add_patch(FancyBboxPatch((x, i + 0.08), 1.14, 0.84, boxstyle="round,pad=0,rounding_size=0.07", color=cores[res], lw=0))
            tinta = TINTA if res == "E" else "white"
            pen = "" if pd.isna(r.pen) else f" ({r.pen:.0f} x {r.pen_adv:.0f})"
            ax.text(x + 0.57, i + 0.25, r.fase, ha="center", va="center", fontsize=9.5, color=tinta)
            ax.text(x + 0.57, i + 0.50, f"{r.gols} x {r.gols_sofridos}" + pen, ha="center", va="center", fontsize=17 if not pen else 13.5, fontweight="bold", color=tinta)
            ax.text(x + 0.57, i + 0.75, r.adversario, ha="center", va="center", fontsize=10.5, color=tinta)
    ax.set_xlim(0, 10.15); ax.set_ylim(len(copas), 0); ax.axis("off")
    fig.legend(handles=[Patch(color=cores[k], label=n) for k, n in (("V", "vitória"), ("E", "empate no tempo jogado"), ("D", "derrota"))], ncol=3, frameon=False,
               loc="lower left", bbox_to_anchor=(0.032, 0.035), fontsize=11)
    fig.text(0.96, 0.054, "Fonte: API-Football.", fontsize=9.3, color=FRACA, ha="right", va="center")
    return fig


def tres_copas(r: pd.DataFrame, v: pd.DataFrame, time="Brasil"):
    itens = list(M_TIMES)
    fig = _folha(f"{time} em 2018, 2022 e 2026: continua criando muito, mas passou a ceder mais", "De cada 100 seleções da mesma Copa, quantas o Brasil supera em cada item. Para fora é melhor; o círculo tracejado é o meio da lista (50).", h=8.2)
    for i, c in enumerate(COPAS):
        ax = fig.add_axes([0.010 + i * 0.327, 0.20, 0.326, 0.60])
        radar(ax, itens, [(r.loc[(c, time), itens], AZUL, "o")], fonte=9.2, escala=False, curto=True)
        fig.text(0.173 + i * 0.327, 0.79, c, fontsize=19, fontweight="bold", ha="center", color=AZUL)
        lugar = lambda m: int(v.loc[c, m].rank(ascending=not M_TIMES[m][2], method="min")[time])
        fig.text(0.173 + i * 0.327, 0.195, f"{lugar('Chances criadas (xG)')}º em chances criadas\n{lugar('Chances cedidas (xG)')}º que menos cedeu chances\n{lugar('Posse de bola')}º em posse de bola\n(entre {len(v.loc[c])} seleções)",
                 fontsize=11.5, ha="center", va="top", linespacing=1.45)
    fig.text(0.04, 0.035, "Chances (xG) sem contar pênaltis. " + FONTE, fontsize=9.3, color=FRACA)
    return fig


def eliminacoes(o: pd.DataFrame, jogos: list[tuple], titulo, sub, resumo, time="Brasil"):
    """Os jogos em que o Brasil saiu: barras do Brasil para a esquerda e do adversário para a direita."""
    itens = [("Finalizações", "finalizacoes", 0), ("No alvo", "no_alvo", 0), ("Gols esperados", "xg", 2), ("Posse de bola", "posse", 0)]
    fig = _folha(titulo, sub, h=7.6)
    for i, (copa, adv) in enumerate(jogos):
        q = o[(o.copa == copa) & (o.time == time) & (o.adversario == adv)]
        r = q.iloc[-1]
        ax = fig.add_axes([0.045 + i * 0.318, 0.235, 0.275, 0.46])
        for k, (nome, col, casas) in enumerate(itens):
            a, b = float(r[col]), float(r[col + "_adv"])
            t = a + b
            s = "%" if col == "posse" else ""
            ax.barh(k, -a / t, 0.44, color=AZUL); ax.barh(k, b / t, 0.44, color=LARANJA)
            ax.text(-0.02, k - 0.40, nome, ha="center", va="center", fontsize=10.5, color=FRACA)
            ax.text(-a / t - 0.02, k, num(a, casas, s), ha="right", va="center", fontsize=12, fontweight="bold" if a > b else "normal")
            ax.text(b / t + 0.02, k, num(b, casas, s), ha="left", va="center", fontsize=12, fontweight="bold" if b > a else "normal")
        ax.axvline(0, color="white", lw=2); ax.set_xlim(-1.02, 1.02); ax.set_ylim(3.5, -0.7); ax.axis("off")
        pen = "" if pd.isna(r.pen) else f"  (pênaltis {r.pen:.0f} x {r.pen_adv:.0f})"
        xc = 0.045 + i * 0.318 + 0.1375
        fig.text(xc, 0.765, f"{copa}, {r.fase.lower()}", ha="center", fontsize=11, color=FRACA)
        fig.text(xc, 0.722, f"Brasil {r.gols} x {r.gols_sofridos} {adv}{pen}", ha="center", fontsize=13.5, fontweight="bold")
    fig.legend(handles=[Patch(color=AZUL, label="Brasil"), Patch(color=LARANJA, label="adversário")], ncol=2, frameon=False, loc="upper right", bbox_to_anchor=(0.965, 0.90), fontsize=11.5)
    _resumo(fig, resumo, y=0.095, h=0.095)
    fig.text(0.04, 0.045, "Gols esperados (xG): quantos gols as chances do jogo costumam render, com pênaltis. " + FONTE, fontsize=9.3, color=FRACA)
    return fig


def notas_do_brasil(j: pd.DataFrame, time="Brasil", n=8):
    fig = _folha(f"Os melhores do {time} em cada Copa, pela nota", f"Os {n} primeiros entre quem jogou {MIN_MINUTOS} minutos ou mais. Nota média da API-Football, de 0 a 10; a barra começa em 6.", h=7.4)
    for i, c in enumerate(COPAS):
        d = j[(j.copa == c) & (j.time == time) & (j.minutos >= MIN_MINUTOS)].nlargest(n, "Nota média").rename(columns={"Nota média": "nota"}).reset_index(drop=True)
        ax = fig.add_axes([0.125 + i * 0.318, 0.10, 0.195, 0.65])
        ax.barh(d.index, d.nota - 6, 0.62, left=6, color=[AZUL if k == 0 else "#A9C3EA" for k in d.index])
        for k, r in d.iterrows():
            ax.text(r.nota + 0.05, k, num(r.nota), va="center", fontsize=11.5, fontweight="bold")
        ax.set_yticks(d.index, d.jogador, fontsize=11); ax.set_ylim(n - 0.4, -0.6); ax.set_xlim(6, 8.9)
        ax.tick_params(length=0); ax.set_xticks([]); ax.spines["bottom"].set_visible(False)
        fig.text(0.125 + i * 0.318, 0.775, c, fontsize=19, fontweight="bold", color=AZUL)
    fig.text(0.04, 0.04, "A nota é uma conta automática, não uma avaliação de treinador. Fonte: API-Football.", fontsize=9.3, color=FRACA)
    return fig


def artilheiros(g: pd.DataFrame, j: pd.DataFrame, time="Brasil", minimo=2):
    d = g[(g.time == time) & (g.tipo != "contra")].copy()
    d["jogador"] = d.id.map(j.drop_duplicates("id", keep="last").set_index("id").jogador).fillna(d.jogador)      # um nome só por jogador
    t = d.pivot_table(index="jogador", columns="copa", values="jogo", aggfunc="size", fill_value=0)
    t = t.assign(total=t.sum(axis=1), ultima=[max(c for c in t.columns if t.loc[k, c]) for k in t.index]).query("total >= @minimo").sort_values(["total", "ultima"], ascending=[False, False])
    copas = [c for c in t.columns if isinstance(c, (int, np.integer))]
    tons = dict(zip(sorted(copas), ["#C3C8CE", "#8E98A3", "#A9C3EA", "#5F8FD6", "#1F4E9C"]))
    fig = _folha(f"Quem fez os gols do {time} nas últimas cinco Copas", f"Jogadores com {minimo} gols ou mais entre 2010 e 2026. Gols contra e disputa de pênaltis não entram.", h=8.4)
    ax = fig.add_axes([0.17, 0.09, 0.78, 0.73])
    for k, (nome, r) in enumerate(t.iterrows()):
        x = 0
        for c in sorted(copas):
            if r[c]:
                ax.barh(k, r[c], 0.66, left=x, color=tons[c], edgecolor="white", linewidth=2)
                ax.text(x + r[c] / 2, k, int(r[c]), ha="center", va="center", color="white" if c in (2022, 2026) else TINTA, fontsize=11)
                x += r[c]
        ax.text(x + 0.1, k, int(r.total), va="center", fontsize=13, fontweight="bold")
    ax.set_yticks(range(len(t)), t.index, fontsize=12); ax.set_ylim(len(t) - 0.4, -0.6); ax.tick_params(length=0); ax.set_xticks([]); ax.spines["bottom"].set_visible(False)
    ax.legend(handles=[Patch(color=tons[c], label=c) for c in sorted(copas)], title="Copa", frameon=False, loc="lower right", fontsize=11.5, title_fontsize=11.5)
    fig.text(0.04, 0.035, "Fonte: API-Football.", fontsize=9.3, color=FRACA)
    return fig


def salvar(fig, nome: str):
    IMAGENS.mkdir(exist_ok=True)
    fig.savefig(IMAGENS / f"{nome}.png", dpi=110, facecolor="white")


# ------------------------------------------------------------------------------------------------------------- painéis
def painel_selecoes(v, r, a=("Brasil", 2026), b=("Espanha", 2026)):
    """Botões para escolher duas seleções, cada uma na Copa que quiser."""
    import ipywidgets as w
    from IPython.display import clear_output, display
    linhas, saida, botao = [], w.Output(), w.Button(description="Comparar", button_style="primary")
    for t, c in (a, b):
        copa = w.Dropdown(options=list(COPAS), value=c, description="Copa:", layout=w.Layout(width="170px"))
        sel = w.Dropdown(options=sorted(v.loc[c].index), value=t, description="Seleção:", layout=w.Layout(width="300px"))

        def troca(m, sel=sel):
            op, antes = sorted(v.loc[m["new"]].index), sel.value
            sel.options = op
            sel.value = antes if antes in op else op[0]
        copa.observe(troca, names="value")
        linhas.append((sel, copa))

    def ver(_):
        with saida:
            clear_output(wait=True)
            try:
                f = comparar_selecoes(v, r, *[(s.value, c.value) for s, c in linhas]); display(f); plt.close(f)
            except ValueError as erro:
                print(erro)
    botao.on_click(ver)
    return w.VBox([w.HBox([*linhas[0]]), w.HBox([*linhas[1], botao]), saida])


def painel_jogadores(j, a=("Vinícius Júnior", 2026), b=("Lamine Yamal", 2026)):
    """Botões para procurar dois jogadores pelo nome, cada um na Copa que quiser."""
    import ipywidgets as w
    from IPython.display import clear_output, display
    vale = j[j.minutos >= MIN_MINUTOS].sort_values("jogador")
    linhas, saida, botao = [], w.Output(), w.Button(description="Comparar", button_style="primary")
    for nome, copa in (a, b):
        txt = w.Text(value=nome, description="Procurar:", continuous_update=False, layout=w.Layout(width="260px"))
        ano = w.Dropdown(options=list(COPAS), value=copa, description="Copa:", layout=w.Layout(width="170px"))
        lista = w.Dropdown(description="Jogador:", layout=w.Layout(width="420px"))

        def atualiza(_=None, txt=txt, ano=ano, lista=lista):
            q = vale[(vale.copa == ano.value) & (vale.jogador + " " + vale.time).map(_sem_acento).str.contains(_sem_acento(txt.value), regex=False)]
            lista.options = [(f"{x.jogador} ({x.time}, {x.funcao.lower()})", x.jogador) for x in q.itertuples()] or [("ninguém com esse nome", None)]
        txt.observe(atualiza, names="value"); ano.observe(atualiza, names="value"); atualiza()
        linhas.append((txt, ano, lista))

    def ver(_):
        with saida:
            clear_output(wait=True)
            try:
                f = comparar_jogadores(j, *[(l.value or t.value, c.value) for t, c, l in linhas]); display(f); plt.close(f)
            except ValueError as erro:
                print(erro)
    botao.on_click(ver)
    return w.VBox([w.HBox(linhas[0]), w.HBox(linhas[1]), botao, saida])
