"""Coleta a Copa do Mundo de 2026 na API-Football (plano pago, uso próprio) e guarda em parquet.

Uso:  python -X utf8 scripts/coletar.py
Cria em dados/:  jogos.parquet, times.parquet, jogadores.parquet, eventos.parquet
A chave vem da variável de ambiente API_FOOTBALL_KEY ou do arquivo Futebol-senhas/api_football.json, na pasta do
usuário, e nunca é impressa.
"""
import json
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

DADOS = Path(__file__).resolve().parents[1] / "dados"
COPA, ANO = 1, 2026


def _ler_chave() -> str:
    if os.environ.get("API_FOOTBALL_KEY"):
        return os.environ["API_FOOTBALL_KEY"].strip()
    texto = (Path.home() / "Futebol-senhas" / "api_football.json").read_text(encoding="utf-8-sig").strip()
    return json.loads(texto)["key"].strip() if texto.startswith("{") else texto


CHAVE = _ler_chave()


def pedir(caminho: str) -> list:
    """Um pedido à API, com até 4 tentativas. Para se a API devolver erro."""
    req = urllib.request.Request("https://v3.football.api-sports.io/" + caminho, headers={"x-apisports-key": CHAVE})
    erro = None
    for t in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.load(r)
            if not d["errors"]:
                time.sleep(0.8)                      # 4 pedidos por vez: abaixo do limite por minuto
                return d["response"]
            erro = d["errors"]
        except Exception as e:                       # rede: tenta de novo
            erro = type(e).__name__
        time.sleep(3 * (t + 1))
    raise RuntimeError(f"{caminho}: {erro}")


def achatar(d: dict, pre: str = "") -> dict:
    saida = {}
    for k, v in d.items():
        saida.update(achatar(v, f"{pre}{k}_") if isinstance(v, dict) else {f"{pre}{k}": v})
    return saida


def guardar(df: pd.DataFrame, nome: str) -> None:
    destino = DADOS / f"{nome}.parquet"
    df.to_parquet(destino, compression="zstd", compression_level=19, index=False)
    assert pd.read_parquet(destino).equals(df), f"{nome}: o arquivo gravado não confere"
    print(f"{nome}: {len(df)} linhas, {destino.stat().st_size / 1024:.0f} KB")


def main() -> None:
    DADOS.mkdir(exist_ok=True)
    brutos = pedir(f"fixtures?league={COPA}&season={ANO}")
    jogos = pd.DataFrame([{
        "jogo": j["fixture"]["id"], "data": j["fixture"]["date"][:10], "fase": j["league"]["round"],
        "situacao": j["fixture"]["status"]["short"], "minutos_jogo": j["fixture"]["status"]["elapsed"],
        "casa": j["teams"]["home"]["name"], "fora": j["teams"]["away"]["name"],
        "gols_casa": j["goals"]["home"], "gols_fora": j["goals"]["away"]} for j in brutos])
    ids = list(jogos["jogo"])
    with ThreadPoolExecutor(4) as fila:
        times = list(fila.map(lambda i: pedir(f"fixtures/statistics?fixture={i}"), ids))
        jogadores = list(fila.map(lambda i: pedir(f"fixtures/players?fixture={i}"), ids))
        eventos = list(fila.map(lambda i: pedir(f"fixtures/events?fixture={i}"), ids))
    t = pd.DataFrame([{"jogo": i, "time": x["team"]["name"], **{s["type"]: s["value"] for s in x["statistics"]}}
                      for i, r in zip(ids, times) for x in r])
    for c in t.columns[2:]:
        t[c] = pd.to_numeric(t[c].astype("string").str.rstrip("%"), errors="coerce")
    p = pd.DataFrame([{"jogo": i, "time": x["team"]["name"], "id": a["player"]["id"], "jogador": a["player"]["name"],
                       **achatar(a["statistics"][0])} for i, r in zip(ids, jogadores) for x in r for a in x["players"]])
    for c in ("games_rating", "passes_accuracy"):
        p[c] = pd.to_numeric(p[c], errors="coerce")
    e = pd.DataFrame([{"jogo": i, **achatar(x)} for i, r in zip(ids, eventos) for x in r])
    for df, nome in ((jogos, "jogos"), (t, "times"), (p, "jogadores"), (e, "eventos")):
        guardar(df.reset_index(drop=True), nome)


if __name__ == "__main__":
    main()
