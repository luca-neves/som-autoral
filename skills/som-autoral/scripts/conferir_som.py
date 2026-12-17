"""Confere o som montado pelo mixar.py. Para com erro (código 1) se algo não bater.

Rodar:  python conferir_som.py mix.json [--musica outro.wav]
Confere:
  1. o mix (ou o vídeo, se o json tem "video") em alvo_lufs ±1 e com pico real até -1 dBTP; no vídeo, o áudio do
     tamanho da imagem;
  2. efeitos dentro do vídeo, cada arquivo presente, no máximo 0,85 efeito por segundo, e o arquivo de créditos
     (CREDITOS.md ou CREDITS.md) na pasta dos efeitos;
  3. com voz e música: a música pelo menos 15 dB abaixo da voz onde as duas tocam juntas, e sem sumir nos respiros
     (acima de -45 dBFS). Trecho com a música calada de propósito vai em "musica_silencio": [[inicio, fim], ...].
Se o vídeo tem batidas (motor.js), quem confere que cada efeito está na batida é o script do vídeo: ele refaz a lista
e compara com a do json. --musica troca o stem de música lido (serve para provar que a conferência pega música alta).
"""
import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_base import SR, ler_audio, medir  # noqa: E402
from mixar import arquivo_do_efeito, carregar  # noqa: E402


def duracao(caminho, fluxo):
    saida = subprocess.run(["ffprobe", "-v", "error", "-select_streams", fluxo, "-show_entries", "stream=duration",
                            "-of", "csv=p=0", str(caminho)], capture_output=True, text=True).stdout.strip()
    return float(saida) if saida else None


def conferir(caminho_json, musica_alternativa=None):
    cfg, abs_ = carregar(caminho_json)
    dur, alvo, erros = cfg["duracao"], cfg.get("alvo_lufs", -14.0), []

    final = abs_(cfg["video"]["saida"]) if cfg.get("video") else abs_(cfg["saida"])
    if not final.exists():
        return [f"{final} não existe: rode o mixar.py"], ""
    if cfg.get("video"):
        dv, da = duracao(final, "v:0"), duracao(final, "a:0")
        if da is None:
            erros.append("o vídeo final não tem áudio")
        elif dv is not None and abs(dv - da) > 0.1:
            erros.append(f"áudio com {da:.2f} s e vídeo com {dv:.2f} s")
    lufs, pico = medir(final)
    if abs(lufs - alvo) > 1.0:
        erros.append(f"loudness {lufs:.1f} LUFS, alvo {alvo:.0f}")
    if pico > -1.0:
        erros.append(f"pico real {pico:.1f} dBTP (máximo -1)")

    efeitos = cfg.get("efeitos", [])
    pasta = abs_(cfg["efeitos_pasta"]) if cfg.get("efeitos_pasta") else None
    for ef in efeitos:
        if not 0 <= ef["tempo"] <= dur - 0.3:
            erros.append(f"'{ef['evento']}' em {ef['tempo']} s fica fora do vídeo ({dur} s)")
        try:
            arquivo_do_efeito(pasta, ef["efeito"])
        except SystemExit as e:
            erros.append(str(e))
    if efeitos and len(efeitos) / dur > 0.85:
        erros.append(f"{len(efeitos) / dur:.2f} efeitos por segundo (máximo 0,85): poluído")
    if efeitos and not any((pasta / n).exists() for n in ("CREDITOS.md", "CREDITS.md")):
        erros.append(f"sem CREDITOS.md (origem e licença dos efeitos) em {pasta}")

    folga_txt = ""
    if cfg.get("voz") and cfg.get("musica") and cfg.get("stems"):
        voz = ler_audio(abs_(cfg["stems"]) / "voz.wav")[:, 0]
        mus = ler_audio(Path(musica_alternativa) if musica_alternativa else abs_(cfg["stems"]) / "musica.wav")[:, 0]
        q = SR // 20                                             # quadros de 50 ms
        n = min(len(voz), len(mus)) // q
        db = lambda x: 20 * np.log10(np.sqrt(np.mean(x[:n * q].reshape(n, q) ** 2, axis=1)) + 1e-9)
        dvz, dms = db(voz), db(mus)
        t = np.arange(n) * 0.05
        # trechos em que o roteiro pede a música calada (abertura em silêncio, pausa dramática): fora das duas contas
        calada = np.zeros(n, bool)
        for ini, fim in cfg.get("musica_silencio", []):
            calada |= (t >= ini) & (t < fim)
        falando = dvz > dvz.max() - 25
        juntas = falando & (dms > -60) & ~calada                 # a folga só existe onde voz e música tocam juntas
        respiro = ~falando & ~calada & (t > 1.0) & (t < dur - 1.5)
        if juntas.any():
            folga = float(np.median(dvz[juntas] - dms[juntas]))
            if folga < 15:
                erros.append(f"a música fica só {folga:.1f} dB abaixo da voz na fala (mínimo 15): atrapalha entender")
            folga_txt = f" · música {folga:.1f} dB abaixo da voz"
        if respiro.any() and float(np.median(dms[respiro])) < -45:
            erros.append("a música some nos respiros (abaixo de -45 dBFS); silêncio de propósito vai em musica_silencio")
    resumo = f"{lufs:.1f} LUFS · pico {pico:.1f} dBTP · {len(efeitos)} efeitos ({len(efeitos) / dur:.2f}/s){folga_txt}"
    return erros, resumo


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mix_json")
    ap.add_argument("--musica")
    a = ap.parse_args()
    erros, resumo = conferir(a.mix_json, a.musica)
    print(resumo)
    if erros:
        sys.exit("NÃO BATE:\n- " + "\n- ".join(erros))
    print("OK: o som confere")
