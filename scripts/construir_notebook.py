"""Monta notebooks/Passo_01_brasil_x_espanha.ipynb. Depois, rodar scripts/executar_notebooks.py."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
celulas = []


def md(texto): celulas.append(("markdown", texto))
def py(texto): celulas.append(("code", texto))


md("""# Brasil x Espanha na Copa de 2026
**A pergunta:** o que a campeã Espanha fez melhor que o Brasil?

**A resposta curta:** a defesa. No ataque os dois ficaram perto. A Espanha cedeu quase três vezes menos chances e sofreu 1 gol em 8 jogos.

**De onde veio a ideia:** a aula *Fontes de Dados no Futebol*, do curso Futebol Interativo, compara as duas seleções. Lá os dados vêm do Sofascore, que proíbe a coleta automática sem autorização. Aqui a fonte é a **API-Football**, paga e feita para isso.

**Termos que aparecem no estudo**
- **Gols esperados (xG):** quantos gols as chances criadas costumam render. Um pênalti vale perto de 0,79.
- **Por 90 minutos:** divide pelo tempo jogado, porque a Espanha fez 8 jogos (um com prorrogação) e o Brasil fez 5.""")
py("""import sys
sys.path.insert(0, "src")
import pandas as pd
import copa26 as c

d = c.ler()
jogos = c.por_jogo(d)
valores, colocacao = c.resumo_times(jogos)
jogadores = c.resumo_jogadores(d["jogadores"])
print(f"{len(d['jogos'])} jogos, {jogos.time.nunique()} seleções, {len(jogadores)} jogadores que entraram em campo")""")
md("""## 1. Os dados estão completos?
Antes de comparar, três conferências: todos os jogos vieram, a soma dos passes dos jogadores bate com a do time, e os gols batem com o placar oficial.""")
py("""t, p, e = d["times"], d["jogadores"], d["eventos"]
soma = p.groupby(["jogo", "time"]).passes_total.sum()
time = t.set_index(["jogo", "time"])["Total passes"]
gols = e[(e.type == "Goal") & (e.detail != "Missed Penalty") & (e.comments != "Penalty Shootout")].groupby("jogo").size()
placar = d["jogos"].set_index("jogo")[["gols_casa", "gols_fora"]].sum(axis=1)
sobra = gols.reindex(placar.index, fill_value=0) - placar
print("Jogos com estatística dos dois times:", (t.groupby("jogo").size() == 2).sum(), "de 104")
print(f"Times em que os passes dos jogadores somam o total do time: {(soma == time.reindex(soma.index)).sum()} de {len(soma)}")
print("Jogos em que a lista de gols não bate com o placar:", (sobra != 0).sum())
sem_nome = e[(e.type == "Goal") & e.player_name.isna()]
print("  gols sem nome de jogador, nesses mesmos jogos:", len(sem_nome), "->", set(sem_nome.jogo) == set(sobra[sobra != 0].index))""")
md("""Nos passes, a única diferença é de 1 passe, no Canadá. Nos gols, 3 jogos têm um registro a mais, sem nome de jogador. Nenhum é do Brasil nem da Espanha, e o estudo usa o **placar oficial**, não essa lista.""")
md("""## 2. Jogo a jogo""")
py("""c.grafico_jogos(jogos).savefig("../imagens/1_jogo_a_jogo.png", dpi=110, bbox_inches="tight")""")
md("""- **Espanha:** nenhum adversário passou de 0,63 gol esperado. Na final, a Argentina criou 0,22 em 120 minutos.
- **Brasil:** três dos cinco adversários passaram de 1.
- **A eliminação para a Noruega engana:** os 2,61 gols esperados do Brasil incluem dois pênaltis, um perdido pelo Bruno Guimarães e um convertido pelo Neymar no fim. Sem eles, foram 1,03 contra 1,05: jogo igual.""")
md("""## 3. Ataque e defesa entre as 48 seleções""")
py("""c.grafico_mapa(valores).savefig("../imagens/2_ataque_e_defesa.png", dpi=110, bbox_inches="tight")""")
py("""sem_escocia = jogos[(jogos.time == "Brazil") & (jogos.time_adv != "Scotland")]
print(f"Brasil, chances criadas por 90 min: {valores.loc['Brazil'].iloc[0]:.2f}   sem o jogo da Escócia: {sem_escocia.xg_sem.sum() * 90 / sem_escocia.minutos_jogo.sum():.2f}")
print(f"Espanha: {valores.loc['Spain'].iloc[0]:.2f}")""")
md("""O Brasil aparece um pouco à frente no ataque, mas isso vem de **um jogo só**: 4,33 gols esperados contra a Escócia. Sem ele, o Brasil cai para baixo da Espanha. Por isso a leitura justa é "ataques parecidos", e não "o Brasil atacou melhor".

Na defesa não há dúvida: a Espanha é a melhor das 48, com folga.""")
md("""### E se os adversários da Espanha foram mais fracos?
Para tirar essa dúvida, comparo cada time com o que **os mesmos adversários** fizeram nos outros jogos deles. O valor 1,00 é o normal; 0,20 quer dizer 20% do normal.""")
py("""normal = c.contra_o_normal(jogos).loc[["Brazil", "Spain"]].rename(index=c.PT)
for nome, r in normal.iterrows():
    print(f"{nome:8s} criou {r.criou:.2f} do normal ({r.lugar_criou:.0f}º de 48)   cedeu {r.cedeu:.2f} do normal ({r.lugar_cedeu:.0f}º de 48)")""")
md("""Descontando os adversários, os ataques ficam **iguais**: 1,65 do Brasil e 1,67 da Espanha. Na defesa, a distância continua: a Espanha cedeu só 20% do que aqueles times costumavam criar, e o Brasil, 67%.""")
md("""## 4. Onde cada um ficou na Copa""")
py("""c.grafico_colocacao(valores, colocacao).savefig("../imagens/3_colocacao.png", dpi=110, bbox_inches="tight")""")
md("""A Espanha ficou com a bola 64% do tempo e deixou os adversários finalizarem 5,5 vezes por 90 minutos. Contra o Brasil foram 9,8. A ligação mais provável é que ter a bola protegeu a defesa, mas estes números não provam a causa.""")
md("""## 5. Os jogadores
A aula ordena os jogadores pela nota média. Sem exigir um tempo mínimo em campo, quem jogou pouco aparece no topo por causa de um jogo bom.""")
py("""tab = jogadores[["jogador", "time", "jogos", "minutos", "nota"]].assign(time=lambda x: x.time.map(c.PT).fillna(x.time))
todos = tab.nlargest(10, "nota").reset_index(drop=True)
minimo = tab[tab.minutos >= c.MIN_MINUTOS].nlargest(10, "nota").reset_index(drop=True)
print(f"No top 10 sem mínimo, {(todos.minutos < c.MIN_MINUTOS).sum()} têm menos de {c.MIN_MINUTOS} minutos")
display(pd.concat({"Sem mínimo": todos, f"Com {c.MIN_MINUTOS} minutos ou mais": minimo}, axis=1).set_axis(range(1, 11)).style.format(
    {(a, "minutos"): "{:.0f}" for a in ("Sem mínimo", f"Com {c.MIN_MINUTOS} minutos ou mais")} |
    {(a, "nota"): "{:.2f}" for a in ("Sem mínimo", f"Com {c.MIN_MINUTOS} minutos ou mais")}, decimal=","))""")
py("""c.grafico_notas(jogadores).savefig("../imagens/4_notas.png", dpi=110, bbox_inches="tight")""")
py("""c.grafico_lideres(jogadores).savefig("../imagens/5_melhores_por_quesito.png", dpi=110, bbox_inches="tight")""")
md("""- **Brasil:** o Vinícius Júnior foi o destaque dos dois times, com 4 gols e 1 assistência em 5 jogos.
- **Espanha:** os três de maior nota são o volante Rodri, o zagueiro Cubarsí e o lateral Porro. Combina com a seção 4: a força estava atrás e na posse de bola.
- **Douglas Santos e Casemiro** lideram em desarmes e interceptações, mas isso também mostra que o Brasil precisou defender mais.""")
md("""## Conclusão
A maior distância entre o Brasil e a campeã não esteve no ataque. Esteve na **defesa e no controle da bola**, mesmo descontando a força dos adversários.

| Por 90 minutos | Brasil | Espanha |
|---|---|---|
| Chances criadas (xG sem pênalti) | 2,01 | 1,76 |
| Chances cedidas (xG sem pênalti) | 0,78 | **0,29** |
| Gols sofridos | 0,80 | **0,12** |
| Posse de bola | 53% | **64%** |

**Limites**
- São só 5 jogos do Brasil e 8 da Espanha. Um jogo muda bastante a média.
- A API não dá gols esperados por jogador nem o lugar dos chutes, então não dá para dizer quem criou as melhores chances.
- A nota é uma conta automática da API-Football, não uma avaliação de treinador.

*Fonte: API-Football, coletado em 24/12/2026. Estudo pessoal, sem fins comerciais.*""")

nb = {"cells": [{"id": f"c{i:02d}", "cell_type": t, "metadata": {}, "source": s.splitlines(keepends=True),
                 **({"outputs": [], "execution_count": None} if t == "code" else {})} for i, (t, s) in enumerate(celulas)],
      "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
(RAIZ / "notebooks" / "Passo_01_brasil_x_espanha.ipynb").write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
