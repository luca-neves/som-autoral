"""Peças comuns dos scripts de som: ler, gravar, medir, somar e filtrar áudio (numpy + ffmpeg; sem scipy)."""
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000


def ler_audio(caminho, inicio=0.0):
    """Decodifica qualquer áudio para estéreo float32 a 48 kHz (pelo ffmpeg). `inicio` corta o começo, em s."""
    bruto = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(inicio), "-i", str(caminho),
                            "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(bruto, dtype=np.float32).reshape(-1, 2).copy()


def gravar_wav(caminho, audio):
    """Grava WAV 16 bits, 48 kHz. Aceita mono (n,) ou estéreo (n, 2)."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if audio.ndim == 1:
        audio = np.stack([audio, audio], axis=1)
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(caminho), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def medir(caminho):
    """Loudness integrada (LUFS) e pico real (dBTP), pelo filtro ebur128 do ffmpeg."""
    saida = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(caminho), "-af", "ebur128=peak=true",
                            "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace").stderr
    resumo = saida[saida.rfind("Summary:"):]
    lufs = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", resumo)
    pico = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", resumo)
    if not lufs or not pico:
        raise SystemExit(f"ERRO: o ffmpeg não mediu {caminho} (arquivo sem áudio?)")
    para_num = lambda m: -200.0 if m.group(1) == "-inf" else float(m.group(1))
    return para_num(lufs), para_num(pico)


def somar(buf, t0, sinal, pan=0.0):
    """Soma um sinal mono no buffer estéreo a partir de t0 (s). pan -1 (esq.) a 1 (dir.); no centro, nível igual."""
    i = int(round(t0 * SR))
    if i >= len(buf) or i < 0:
        return
    n = min(len(sinal), len(buf) - i)
    buf[i:i + n, 0] += sinal[:n] * np.sqrt(1 - pan)
    buf[i:i + n, 1] += sinal[:n] * np.sqrt(1 + pan)


def biquad(x, tipo, freq, q=0.707):
    """Filtro de 2 polos (receitas RBJ). tipo: 'passa-baixa', 'passa-alta' ou 'passa-banda'.
    `freq` pode ser um número ou um array do tamanho de x (filtro que varre, como no whoosh)."""
    freq = np.broadcast_to(np.asarray(freq, dtype=float), x.shape)
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    bloco = 32   # recalcula os coeficientes a cada 32 amostras: varredura suave e rápida o bastante
    for ini in range(0, len(x), bloco):
        w0 = 2 * np.pi * min(freq[ini], SR * 0.45) / SR
        alfa, cw = np.sin(w0) / (2 * q), np.cos(w0)
        if tipo == "passa-baixa":
            b0, b1, b2 = (1 - cw) / 2, 1 - cw, (1 - cw) / 2
        elif tipo == "passa-alta":
            b0, b1, b2 = (1 + cw) / 2, -(1 + cw), (1 + cw) / 2
        else:
            b0, b1, b2 = alfa, 0.0, -alfa
        a0, a1, a2 = 1 + alfa, -2 * cw, 1 - alfa
        b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
        for i in range(ini, min(ini + bloco, len(x))):
            xi = x[i]
            yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            x2, x1, y2, y1 = x1, xi, y1, yi
            y[i] = yi
    return y


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def tempo(dur):
    return np.arange(int(dur * SR)) / SR
