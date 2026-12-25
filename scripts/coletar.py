"""Coleta as Copas do Mundo na API-Football (plano pago, uso próprio) e guarda a resposta como veio.

Uso:  python -X utf8 scripts/coletar.py [2018 2022 ...]     (sem anos: as cinco Copas)
Cria: dados/brutos/copa_<ano>.json.gz, uma lista de jogos com eventos, escalações, times e jogadores.
2010 e 2014 só têm placar, eventos e escalação; 2018, 2022 e 2026 têm também as estatísticas.
A chave vem da variável de ambiente API_FOOTBALL_KEY ou do arquivo Futebol-senhas/api_football.json, na pasta do
usuário, e nunca é impressa.
"""
import gzip
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BRUTOS = Path(__file__).resolve().parents[1] / "dados" / "brutos"
COPA, ANOS = 1, (2010, 2014, 2018, 2022, 2026)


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
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
            if not d["errors"]:
                return d["response"]
            erro = d["errors"]
        except Exception as e:                       # rede: tenta de novo
            erro = type(e).__name__
        time.sleep(3 * (t + 1))
    raise RuntimeError(f"{caminho}: {erro}")


def copa(ano: int) -> None:
    ids = [j["fixture"]["id"] for j in pedir(f"fixtures?league={COPA}&season={ano}")]
    jogos = []
    for i in range(0, len(ids), 20):                 # a API entrega até 20 jogos completos por pedido
        jogos += pedir("fixtures?ids=" + "-".join(map(str, ids[i:i + 20])))
    assert sorted(j["fixture"]["id"] for j in jogos) == sorted(ids), f"{ano}: faltou jogo"
    destino = BRUTOS / f"copa_{ano}.json.gz"
    with gzip.open(destino, "wt", encoding="utf-8") as f:
        json.dump(jogos, f, ensure_ascii=False)
    print(f"{ano}: {len(jogos)} jogos, {destino.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    BRUTOS.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as fila:
        list(fila.map(copa, [int(a) for a in sys.argv[1:]] or ANOS))
