"""Mixa voz + música + efeitos num WAV em -14 LUFS, com a música abaixando sozinha quando alguém fala.

Rodar:  python mixar.py mix.json
mix.json (caminhos relativos à pasta do json + "base"):
  {"base": "..", "duracao": 33.9,
   "voz": {"arquivo": "proj/media/narracao.wav", "inicio": 0.4},        (opcional)
   "musica": {"arquivo": "som/trilha.wav"},                              (opcional)
   "efeitos_pasta": "som/efeitos",
   "efeitos": [{"evento": "barra 1 cresce", "tempo": 0.35, "efeito": "clique-suave", "volume": 0.22,
                "inicio_no_arquivo": 0}],
   "saida": "proj/media/mix.wav", "stems": "som/stems",
   "video": {"entrada": "out/final-narrado.mp4", "saida": "out/final-com-som.mp4"},   (opcional: troca o áudio)
   "alvo_lufs": -14, "musica_abaixo_da_voz": 17, "duck_db": 6}
Volume de efeito: linear, 0,15–0,35 (fica embaixo da voz). Música: medida em LUFS e posta `musica_abaixo_da_voz` dB
abaixo da voz; enquanto a voz fala, abaixa mais `duck_db` dB (ataque 30 ms, soltura 400 ms).
Saem também os stems (voz.wav, musica.wav) no nível final: o conferir_som.py mede a folga entre eles.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_base import SR, gravar_wav, ler_audio, medir, somar  # noqa: E402


def carregar(caminho_json):
    caminho_json = Path(caminho_json).resolve()
    cfg = json.loads(caminho_json.read_text(encoding="utf-8"))
    base = (caminho_json.parent / cfg.get("base", ".")).resolve()
    return cfg, (lambda rel: (base / rel).resolve())


def arquivo_do_efeito(pasta, nome):
    for ext in (".wav", ".mp3"):
        if (pasta / f"{nome}{ext}").exists():
            return pasta / f"{nome}{ext}"
    raise SystemExit(f"ERRO: efeito '{nome}' não está em {pasta}")


def ganho_de_ducking(voz, duck_db):
    """Envelope da fala em quadros de 10 ms → ganho da música (1 = cheio, menor enquanto alguém fala)."""
    quadro = SR // 100
    n = len(voz) // quadro
    rms = np.sqrt(np.mean(voz[:n * quadro, 0].reshape(n, quadro) ** 2, axis=1))
    falando = (rms > rms.max() * 10 ** (-35 / 20)).astype(float)
    env, e = np.zeros(n), 0.0
    for i, alvo in enumerate(falando):
        e += (alvo - e) * (1 - np.exp(-0.01 / (0.03 if alvo > e else 0.4)))
        env[i] = e
    ganho = 1 - (1 - 10 ** (-duck_db / 20)) * env
    return np.interp(np.arange(len(voz)) / SR, (np.arange(n) + 0.5) / 100, ganho)


def mixar(caminho_json):
    cfg, abs_ = carregar(caminho_json)
    dur = cfg["duracao"]
    alvo = cfg.get("alvo_lufs", -14.0)
    tmp = Path(tempfile.mkdtemp(prefix="som-autoral-"))
    try:
        voz = np.zeros((int(dur * SR), 2))
        if cfg.get("voz"):
            v = ler_audio(abs_(cfg["voz"]["arquivo"]))
            somar(voz, cfg["voz"].get("inicio", 0.0), v.mean(axis=1))

        musica = np.zeros_like(voz)
        if cfg.get("musica"):
            m = ler_audio(abs_(cfg["musica"]["arquivo"]))[:len(voz)]
            musica[:len(m)] = m
            if cfg.get("voz"):
                # nível da música pelo da voz, medido em LUFS (não no olho), depois o ducking
                gravar_wav(tmp / "voz.wav", voz)
                gravar_wav(tmp / "musica.wav", musica)
                lv, lm = medir(tmp / "voz.wav")[0], medir(tmp / "musica.wav")[0]
                musica *= 10 ** ((lv - cfg.get("musica_abaixo_da_voz", 17.0) - lm) / 20)
                musica *= ganho_de_ducking(voz, cfg.get("duck_db", 6.0))[:, None]

        efeitos = np.zeros_like(voz)
        pasta = abs_(cfg["efeitos_pasta"]) if cfg.get("efeitos_pasta") else None
        for ef in cfg.get("efeitos", []):
            som = ler_audio(arquivo_do_efeito(pasta, ef["efeito"]), ef.get("inicio_no_arquivo", 0.0))
            somar(efeitos, ef["tempo"], som.mean(axis=1) * ef["volume"])

        mix = voz + musica + efeitos
        gravar_wav(tmp / "mix.wav", mix * 0.5)            # metade: medir sem cortar pico
        ganho = 0.5 * 10 ** ((alvo - medir(tmp / "mix.wav")[0]) / 20)
        gravar_wav(tmp / "mix_ganho.wav", np.clip(mix * ganho * 0.5, -1, 1))
        saida = abs_(cfg["saida"])
        saida.parent.mkdir(parents=True, exist_ok=True)
        # o ffmpeg devolve os +6 dB com limitador em -1,5 dBFS: nada estoura
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp / "mix_ganho.wav"), "-af",
                        "volume=6.0206dB,alimiter=limit=0.84:attack=5:release=60:level=disabled",
                        "-ar", str(SR), "-c:a", "pcm_s16le", str(saida)], check=True)
        if cfg.get("stems"):
            gravar_wav(abs_(cfg["stems"]) / "voz.wav", voz * ganho)
            gravar_wav(abs_(cfg["stems"]) / "musica.wav", musica * ganho)
        if cfg.get("video"):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(abs_(cfg["video"]["entrada"])), "-i", str(saida),
                            "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                            str(abs_(cfg["video"]["saida"]))], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    n = len(cfg.get("efeitos", []))
    print(f"mix em {saida}: {n} efeitos ({n / dur:.2f}/s)" + (f", vídeo {cfg['video']['saida']}" if cfg.get("video") else ""))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    mixar(sys.argv[1])
