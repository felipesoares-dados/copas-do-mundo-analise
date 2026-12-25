# Brasil x Espanha na Copa de 2026

O que a campeã Espanha fez melhor que o Brasil? **A defesa.** No ataque os dois ficaram iguais, descontando a força dos adversários.

O estudo compara as duas seleções com as outras 46, nos 104 jogos da Copa.

![Ataque e defesa das 48 seleções](imagens/2_ataque_e_defesa.png)

## Resultados

| Por 90 minutos | Brasil | Espanha |
|---|---|---|
| Chances criadas (gols esperados, sem pênalti) | 2,01 | 1,76 |
| Chances cedidas (gols esperados, sem pênalti) | 0,78 | **0,29** |
| Gols sofridos | 0,80 | **0,12** |
| Posse de bola | 53% | **64%** |

- **Ataques parecidos:** o Brasil aparece na frente por causa de um jogo só, contra a Escócia. Comparados com o que os mesmos adversários cederam nos outros jogos, os dois criaram praticamente o mesmo (1,65 e 1,67 vezes o normal).
- **Defesa muito diferente:** a Espanha cedeu 20% das chances que aqueles adversários costumavam criar, a melhor marca das 48 seleções. O Brasil cedeu 67%.
- **A eliminação para a Noruega:** 2,61 gols esperados a 1,05 para o Brasil, mas com dois pênaltis na conta. Sem eles, 1,03 a 1,05.
- **Jogadores:** entre quem jogou 270 minutos ou mais, o Vinícius Júnior teve a maior nota dos dois times (8,04). Na Espanha, os três primeiros foram Rodri, Cubarsí e Porro.

![Chances criadas e cedidas em cada jogo](imagens/1_jogo_a_jogo.png)

![Colocação entre as 48 seleções](imagens/3_colocacao.png)

O estudo completo, com as conferências dos dados e os gráficos dos jogadores: **[Passo_01](notebooks/Passo_01_brasil_x_espanha.ipynb)**.

## Estrutura

```
├── README.md
├── requirements.txt
├── dados/          <- fora do repositório público
├── imagens/        <- os cinco gráficos
├── notebooks/
│   ├── Passo_01_brasil_x_espanha.ipynb
│   └── src/        <- copa26.py: contas e gráficos
└── scripts/        <- coletar.py (dados), construir_notebook.py e executar_notebooks.py
```

## Como rodar

Precisa de uma chave da [API-Football](https://www.api-football.com/) com acesso à temporada de 2026, na variável de ambiente `API_FOOTBALL_KEY`.

```powershell
pip install -r requirements.txt
python -X utf8 scripts\coletar.py               # cria a pasta dados\, com cerca de 315 pedidos à API
python -X utf8 scripts\construir_notebook.py
python -X utf8 scripts\executar_notebooks.py
```

## Limites conhecidos

- São só 5 jogos do Brasil e 8 da Espanha: um jogo muda bastante a média.
- A API não informa gols esperados por jogador nem o lugar dos chutes.
- O pênalti é descontado por um valor aproximado, 0,79 gol esperado cada.
- A nota dos jogadores é uma conta automática da API-Football, não uma avaliação de treinador.

## Licença

O código deste projeto está sob a licença [MIT](LICENSE): pode ser usado e adaptado, mantendo o crédito.
Os dados são da API-Football e **não** entram nessa licença. A base não é republicada aqui, só os resultados do estudo.

Projetos irmãos: [statsbomb-analise](https://github.com/felipesoares-dados/statsbomb-analise), com a Copa de 2022, e [contratacoes-cruzeiro](https://github.com/felipesoares-dados/contratacoes-cruzeiro).
Estudo inspirado na aula *Fontes de Dados no Futebol*, da Futebol Interativo (Ciência de Dados).

Autor: Felipe Soares (estudos de ciência de dados). Dados: API-Football, coletados em 24/12/2026.
