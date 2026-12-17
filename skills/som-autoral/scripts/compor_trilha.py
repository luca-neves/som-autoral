"""Compõe a música de fundo nota por nota (piano elétrico, baixo, bumbo, palma, chimbal): autoria própria.

Rodar:  python compor_trilha.py trilha.json saida.wav
trilha.json:
  {"duracao": 33.9, "bpm": 100, "tonica": 62, "progressao": "otimista",
   "secoes": [{"inicio": 0, "estilo": "calmo"}, {"inicio": 10.4, "estilo": "anda"},
              {"inicio": 18.8, "estilo": "explica"}, {"inicio": 30.1, "estilo": "fim"}],
   "acorde_final": 30.55}
  tonica: nota MIDI da tônica (62 = Ré). progressao: otimista (I–V–vi–IV), reflexiva (vi–IV–I–V) ou tensa (menor).
  estilos: calmo (bumbo no 1 e 3, chimbal leve) · anda (palma no 2 e 4, baixo andando, bumbo extra) ·
           explica (sem bumbo, palma baixa) · fim (só o acorde final em acorde_final, que soa até acabar).
  O início de cada seção é arredondado para a colcheia mais próxima: a mudança cai no tempo da música.
Mesmo json, mesma música (semente fixa). A saída tem pico em -6 dBFS; o nível no vídeo é decidido no mixar.py.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_base import SR, gravar_wav, hz, somar, tempo  # noqa: E402

# acordes em semitons a partir da tônica (4 notas) e o baixo de cada um
PROGRESSOES = {
    "otimista": ([[0, 4, 7, 11], [-5, -1, 2, 9], [-3, 0, 4, 7], [-7, -3, 0, 4]], [-24, -29, -27, -31]),
    "reflexiva": ([[-3, 0, 4, 7], [-7, -3, 0, 4], [0, 4, 7, 11], [-5, -1, 2, 9]], [-27, -31, -24, -29]),
    "tensa": ([[0, 3, 7, 10], [-4, 0, 3, 7], [3, 7, 10, 14], [-2, 2, 5, 10]], [-24, -28, -21, -26]),
}
rng = np.random.default_rng(7)


def tecla(f, vel, sustenta=1.4, dur=2.6):
    """Piano elétrico: harmônicos que somem mais rápido quanto mais agudos, um 'tine' no ataque e tremolo leve."""
    t = tempo(dur)
    s = sum(a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * h / sustenta)
            for h, a in ((1, 1.0), (2, 0.4), (3, 0.15), (4, 0.06)))
    s += 0.04 * np.sin(2 * np.pi * f * 7 * t) * np.exp(-t / 0.05)
    return vel * s * np.minimum(1, t / 0.004) * (1 + 0.12 * np.sin(2 * np.pi * 4.5 * t))


def baixo(f, vel, dur=0.55):
    t = tempo(dur)
    s = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t)
    return vel * s * np.minimum(1, t / 0.005) * np.exp(-t / 0.35)


def bumbo(vel):
    t = tempo(0.4)
    freq = 45 + 80 * np.exp(-t / 0.035)               # cai de 125 para 45 Hz: o "tum"
    return vel * np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t / 0.16)


def chimbal(vel):
    t = tempo(0.08)
    agudo = np.diff(np.diff(rng.standard_normal(len(t)), prepend=0), prepend=0) / 4   # ruído só com agudos
    return vel * agudo * np.exp(-t / 0.02)


def palma(vel):
    t = tempo(0.25)
    ruido = np.diff(np.convolve(rng.standard_normal(len(t)), np.ones(4) / 4, "same"), prepend=0)
    env = sum(np.exp(-np.clip(t - k, 0, None) / 0.008) * (t >= k) for k in (0, 0.01, 0.02)) + 0.6 * np.exp(-t / 0.1)
    return vel * ruido * env


def compor(cfg):
    dur, batida = cfg["duracao"], 60 / cfg["bpm"]
    acordes, baixos = PROGRESSOES[cfg.get("progressao", "otimista")]
    tonica = cfg.get("tonica", 62)
    colcheia = batida / 2
    secoes = sorted(({"inicio": round(s["inicio"] / colcheia) * colcheia, "estilo": s["estilo"]}
                     for s in cfg["secoes"]), key=lambda s: s["inicio"])
    fim = next((s["inicio"] for s in secoes if s["estilo"] == "fim"), dur)
    buf = np.zeros((int(dur * SR), 2))

    def estilo(t):
        atual = secoes[0]["estilo"]
        for s in secoes:
            if t >= s["inicio"]:
                atual = s["estilo"]
        return atual

    compasso = 0
    while compasso * 4 * batida < fim:
        tb = compasso * 4 * batida
        ac = [tonica + n for n in acordes[compasso % 4]]
        bx = tonica + baixos[compasso % 4]
        for i, nota in enumerate(ac):                     # acorde no 1 e de novo, mais leve, no "e" do 3
            somar(buf, tb, tecla(hz(nota), 0.22), pan=-0.3 + 0.2 * i)
            if tb + 2.5 * batida < fim:
                somar(buf, tb + 2.5 * batida, tecla(hz(nota), 0.12), pan=-0.3 + 0.2 * i)
        for b in range(8):                                # colcheias do compasso
            t = tb + b * colcheia
            e = estilo(t)
            if e == "fim" or t >= fim:
                break
            tempo_no_compasso = b / 2
            if (e in ("calmo", "anda") and tempo_no_compasso in (0, 2)) or (e == "anda" and tempo_no_compasso == 1.5):
                somar(buf, t, bumbo(0.55 if tempo_no_compasso != 1.5 else 0.35))
            if (e == "anda" and tempo_no_compasso in (0, 1.5, 2, 3.5)) or (e != "anda" and tempo_no_compasso in (0, 2)):
                somar(buf, t, baixo(hz(bx), 0.35))
            if e in ("anda", "explica") and tempo_no_compasso in (1, 3):
                somar(buf, t, palma(0.12 if e == "anda" else 0.07), pan=0.1)
            vel = {"calmo": 0.05, "anda": 0.09, "explica": 0.05}.get(e, 0.05) * (1.0 if b % 2 == 0 else 0.6)
            somar(buf, t + (0.02 if b % 2 else 0), chimbal(vel), pan=0.35)   # 20 ms de swing no contratempo
        compasso += 1

    final = cfg.get("acorde_final")
    if final is not None:                                 # acorde da tônica longo, com o baixo
        for i, n in enumerate(acordes[0]):
            somar(buf, final, tecla(hz(tonica + n), 0.2, sustenta=3.0, dur=4.0), pan=-0.3 + 0.2 * i)
        somar(buf, final, baixo(hz(tonica + baixos[0]), 0.35, dur=2.0))

    t = np.arange(len(buf)) / SR
    buf *= np.minimum(1, t / 0.3)[:, None]                                # entra sem estalo
    buf *= np.clip((dur - t) / 1.2, 0, 1)[:, None] ** 2                   # some no último 1,2 s
    return buf / np.max(np.abs(buf)) * 0.5


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    gravar_wav(sys.argv[2], compor(cfg))
    print(f"trilha de {cfg['duracao']} s ({cfg['bpm']} BPM, {cfg.get('progressao', 'otimista')}) em {sys.argv[2]}")
