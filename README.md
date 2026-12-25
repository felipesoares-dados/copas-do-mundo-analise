# Copas do Mundo: seleções, jogadores e o Brasil de 2010 a 2026

Estudo de 360 jogos de cinco Copas: limpeza dos dados passo a passo, comparação de seleções, comparação de jogadores e o que mudou no Brasil.

![Brasil em três Copas](imagens/04_tres_copas.png)

## O que o estudo mostra

- **O Brasil continua criando muito.** Descontada a força dos adversários, ficou entre as cinco seleções que mais criaram chances em 2018, 2022 e 2026.
- **A defesa deixou de ser a melhor.** Foi a que menos cedeu chances em 2018 e 2022, e a 8ª em 2026.
- **As eliminações foram diferentes.** Contra Bélgica (2018) e Croácia (2022), o Brasil criou bem mais. Contra a Noruega (2026), sem os dois pênaltis, as chances foram quase iguais.
- **A Espanha ganhou a Copa de 2026 pela defesa e pela posse.** Foi a que menos cedeu chances e a que menos sofreu gols por jogo.

![Vinícius Júnior x Lamine Yamal](imagens/03_vini_x_yamal.png)

## Os notebooks

| Passo | O que tem |
|---|---|
| [01. Limpeza dos dados](notebooks/Passo_01_limpeza_dos_dados.ipynb) | vazios, nomes, registros errados, outliers, redução dos tipos (81% menos memória) e conferências |
| [02. Comparar seleções](notebooks/Passo_02_comparar_selecoes.ipynb) | mapa das 48, dez seleções lado a lado, gráfico de área e botões para escolher duas |
| [03. Comparar jogadores](notebooks/Passo_03_comparar_jogadores.ipynb) | gráfico de área com 17 estatísticas e botões para escolher dois jogadores |
| [04. O Brasil nas Copas](notebooks/Passo_04_brasil_nas_copas.ipynb) | todos os jogos, artilheiros, o que mudou e as eliminações |

## Como as comparações são feitas

- Números por 90 minutos, com o tempo real de cada jogo.
- Cada seleção e cada jogador é comparado só com os **da mesma Copa**, porque a contagem de duelos, dribles e bloqueios mudou. Jogadores, só com os da mesma função e com 180 minutos ou mais.
- "Supera 80" quer dizer melhor que 80 em cada 100.

## Limites

- São de 3 a 8 jogos por seleção em cada Copa: os resultados são pistas, não provas.
- 2010 e 2014 só têm placares, gols e escalações.
- O xG de 2018 e 2022 é da StatsBomb, e o de 2026 é da API-Football.

## Dados

- **API-Football:** plano pago, uso próprio. Os dados não são republicados aqui; com uma chave sua, `scripts/coletar.py` refaz a coleta.
- **StatsBomb Open Data:** xG e função dos jogadores em 2018 e 2022, a partir do projeto [statsbomb-analise](https://github.com/felipesoares-dados/statsbomb-analise).

<img src="imagens/statsbomb_logo.png" alt="Dados: StatsBomb" width="220">

```text
python scripts/coletar.py            # 5 Copas, menos de 1 minuto
python scripts/statsbomb.py          # xG e funções de 2018 e 2022
python scripts/construir_notebooks.py
python scripts/executar_notebooks.py
```

Código sob a licença MIT. Autor: Felipe Soares.
Os dados e o logo da StatsBomb e os dados da API-Football **não** entram nessa licença; valem os termos de cada uma.
