"""Exemplo completo: o som de uma vinheta de 12 s, só com o que a skill gera (efeitos e trilha sintetizados).

A vinheta imaginada: um gráfico de barras cresce, a cena troca para um recibo que imprime linha a linha, o valor
economizado aparece e a marca pousa no fim. Este arquivo só sabe ONDE cada som entra; COMO sintetizar, compor e
mixar fica nos scripts da skill.

Rodar (com ffmpeg no PATH):
  python exemplos/vinheta/montar_vinheta.py              gera efeitos/, trilha.wav, saida/vinheta.wav e .mp3
  python exemplos/vinheta/montar_vinheta.py --conferir   confere loudness, pico, densidade e créditos
Num vídeo de verdade, os tempos saem do motor da animação (a mesma constante que move a tela), nunca digitados.
"""
import json
import subprocess
import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parent
SCRIPTS = PASTA.parents[1] / "skills" / "som-autoral" / "scripts"
DURACAO = 12.0

# batidas da imagem: (o que acontece na tela, segundo)
BATIDAS = {
    "barra 1": 0.6, "barra 2": 0.9, "barra 3": 1.2,
    "destaque na maior barra": 2.4,
    "troca para o recibo": 4.0,
    "linha 1": 4.8, "linha 2": 5.4,
    "valor economizado": 7.0,
    "marca": 9.6,
}


def efeitos():
    """Um efeito por batida que importa; volume linear 0,15–0,35."""
    b = BATIDAS
    sons = [(f"{nome} cresce", b[nome], "clique-suave", 0.22, 0.0) for nome in ("barra 1", "barra 2", "barra 3")]
    sons += [
        ("destaque na maior barra", b["destaque na maior barra"], "ping", 0.25, 0.0),
        ("troca para o recibo", b["troca para o recibo"], "whoosh", 0.25, 0.0),
        ("recibo começa a imprimir", b["linha 1"], "impressora", 0.22, 0.0),
        ("linha 2", b["linha 2"], "tecla", 0.20, 0.0),
        ("valor economizado", b["valor economizado"], "moeda", 0.28, 0.0),
        # a subida tem 3 s: começa 3 s antes para culminar na marca
        ("antecipa a marca", b["marca"] - 3.0, "subida", 0.18, 0.0),
        ("marca pousa", b["marca"], "impacto-grave", 0.30, 0.0),
    ]
    return [{"evento": e, "tempo": round(t, 3), "efeito": n, "volume": v, "inicio_no_arquivo": i}
            for e, t, n, v, i in sorted(sons, key=lambda s: s[1])]


def configuracoes():
    trilha = {  # arranjo amarrado à história: gráfico calmo → recibo anda → acorde final na marca
        "duracao": DURACAO, "bpm": 104, "tonica": 62, "progressao": "otimista",
        "secoes": [{"inicio": 0, "estilo": "calmo"}, {"inicio": BATIDAS["troca para o recibo"], "estilo": "anda"},
                   {"inicio": BATIDAS["valor economizado"], "estilo": "explica"},
                   {"inicio": BATIDAS["marca"] - 0.4, "estilo": "fim"}],
        "acorde_final": BATIDAS["marca"]}
    mix = {
        "base": ".", "duracao": DURACAO,
        "musica": {"arquivo": "trilha.wav"},
        "efeitos_pasta": "efeitos", "efeitos": efeitos(),
        "saida": "saida/vinheta.wav", "stems": "stems", "alvo_lufs": -14}
    return trilha, mix


def rodar(script, *args):
    codigo = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / script), *map(str, args)]).returncode
    if codigo:
        sys.exit(codigo)


def montar():
    trilha, mix = configuracoes()
    (PASTA / "trilha.json").write_text(json.dumps(trilha, ensure_ascii=False, indent=1), encoding="utf-8")
    (PASTA / "mix.json").write_text(json.dumps(mix, ensure_ascii=False, indent=1), encoding="utf-8")
    rodar("sintetizar_efeitos.py", PASTA / "efeitos", "--conferir")
    rodar("compor_trilha.py", PASTA / "trilha.json", PASTA / "trilha.wav")
    rodar("mixar.py", PASTA / "mix.json")
    wav = PASTA / "saida" / "vinheta.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-b:a", "192k", str(wav.with_suffix(".mp3"))],
                   check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-lavfi",
                    "showspectrumpic=s=1600x400:legend=1:scale=log,format=rgb24",
                    str(PASTA / "saida" / "espectrograma.png")], check=True)
    print(f"pronto: {wav.with_suffix('.mp3')}")


if __name__ == "__main__":
    if "--conferir" in sys.argv:
        rodar("conferir_som.py", PASTA / "mix.json", *sys.argv[2:])
    else:
        montar()
