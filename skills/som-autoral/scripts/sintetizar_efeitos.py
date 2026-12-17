"""Kit de efeitos sonoros sintetizados em código: autoria própria, uso livre (orgânico, YouTube, anúncio).

Rodar:  python sintetizar_efeitos.py <pasta_de_saida>             gera os 13 efeitos em WAV (48 kHz)
        python sintetizar_efeitos.py <pasta_de_saida> --conferir  gera e confere cada arquivo (para se algum falhar)
        python sintetizar_efeitos.py --lista                      mostra nome, duração e uso de cada efeito

Mesma entrada, mesmo som: o ruído usa semente fixa. Cada efeito sai com pico em -1 dBFS; o volume de cada uso
fica na lista de efeitos do vídeo (o mix.json), não aqui.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_base import SR, biquad, gravar_wav, tempo  # noqa: E402

rng = np.random.default_rng(2026)


def ruido(dur):
    return rng.standard_normal(int(dur * SR))


def env_exp(t, tau, ataque=0.002):
    return np.minimum(1, t / ataque) * np.exp(-t / tau)


# ------------------------------------------------------------------ os efeitos
def clique():
    """Clique seco de interface: estalo de ruído + um 'tic' agudo curtíssimo."""
    t = tempo(0.12)
    s = biquad(ruido(0.12), "passa-banda", 3500, 1.2) * env_exp(t, 0.004, 0.0005)
    s += 0.5 * np.sin(2 * np.pi * 2400 * t) * env_exp(t, 0.012, 0.0005)
    return s


def clique_suave():
    """Clique baixo e abafado: seleção discreta, barra que cresce."""
    t = tempo(0.12)
    s = biquad(ruido(0.12), "passa-baixa", 1800, 0.9) * env_exp(t, 0.006, 0.001)
    s += 0.6 * np.sin(2 * np.pi * 900 * t) * env_exp(t, 0.015, 0.001)
    return s


def tecla():
    """Tecla mecânica: o toque e a volta, 55 ms depois, com corpo grave curto."""
    t = tempo(0.2)
    toque = biquad(ruido(0.2), "passa-banda", 2600, 1.5) * env_exp(t, 0.005, 0.0005)
    corpo = 0.6 * np.sin(2 * np.pi * 190 * t) * env_exp(t, 0.02, 0.001)
    volta = np.zeros_like(t)
    i = int(0.055 * SR)
    volta[i:] = 0.45 * (biquad(ruido(0.2), "passa-banda", 3400, 1.5) * env_exp(t, 0.004, 0.0005))[:len(t) - i]
    return toque + corpo + volta


def pop():
    """Pop de elemento entrando: seno que cai de 900 para 300 Hz em 40 ms."""
    t = tempo(0.15)
    freq = 300 + 600 * np.exp(-t / 0.012)
    return np.sin(2 * np.pi * np.cumsum(freq) / SR) * env_exp(t, 0.035, 0.001)


def _whoosh(dur, f_ini, f_fim):
    t = tempo(dur)
    freq = f_ini * (f_fim / f_ini) ** (t / dur)                        # varredura exponencial
    forma = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5               # incha e some
    # dois filtros em série: corta mais fora da faixa e o "ar" soa como passagem, não como chiado
    return biquad(biquad(ruido(dur), "passa-banda", freq, 1.3), "passa-banda", freq, 1.3) * forma


def whoosh():
    """Passagem de ar: troca de cena. Varre de 300 a 4000 Hz em 0,6 s."""
    return _whoosh(0.6, 300, 4000)


def whoosh_curto():
    """Passagem rápida: zoom, elemento que desliza."""
    return _whoosh(0.32, 600, 5000)


def subida():
    """Subida (riser) de 3 s que culmina no fim: ruído que abre + tom que sobe de 200 a 1200 Hz.
    Para culminar numa batida, comece em (batida - 3 s) ou corte o começo com inicio_no_arquivo."""
    dur = 3.0
    t = tempo(dur)
    cresce = (t / dur) ** 2.2 * np.minimum(1, (dur - t) / 0.04)
    ar = biquad(ruido(dur), "passa-banda", 400 * (12 ** (t / dur)), 0.8)
    tom = np.sin(2 * np.pi * np.cumsum(200 * 6 ** (t / dur)) / SR)
    return (ar + 0.35 * tom) * cresce


def impacto_grave():
    """Impacto grave: marca ou manchete que pousa. Bumbo longo de 70 → 38 Hz + baque de ruído, com saturação leve."""
    t = tempo(1.3)
    freq = 38 + 32 * np.exp(-t / 0.08)
    corpo = np.sin(2 * np.pi * np.cumsum(freq) / SR) * env_exp(t, 0.45, 0.002)
    baque = biquad(ruido(1.3), "passa-baixa", 900, 0.8) * env_exp(t, 0.03, 0.001)
    return np.tanh(1.6 * (corpo + 0.5 * baque))


def sino():
    """Sino suave de confirmação: duas notas (Mi e Sol#), parciais inarmônicos de sino, 80 ms entre elas."""
    t = tempo(1.8)

    def nota(f):
        return sum(a * np.sin(2 * np.pi * f * r * t) * env_exp(t, tau, 0.002)
                   for r, a, tau in ((1, 1.0, 0.8), (2.76, 0.35, 0.35), (5.4, 0.12, 0.15)))
    s = nota(1318.5)
    i = int(0.08 * SR)
    s[i:] += 0.8 * nota(1661.2)[:len(t) - i]
    return s


def ping():
    """Ping de dado: um número que acende."""
    t = tempo(0.6)
    return (np.sin(2 * np.pi * 1760 * t) + 0.3 * np.sin(2 * np.pi * 3520 * t)) * env_exp(t, 0.12, 0.001)


def risco():
    """Risco de caneta: sublinhado, círculo à mão. Ruído agudo com aspereza de 35 Hz."""
    t = tempo(0.35)
    aspero = 0.6 + 0.4 * np.abs(np.sin(2 * np.pi * 35 * t))
    forma = np.sin(np.pi * t / 0.35) ** 0.6
    return biquad(ruido(0.35), "passa-banda", 3200, 0.9) * aspero * forma


def impressora():
    """Impressora de comanda: 0,45 s de estalos a 70 por segundo, com zumbido de motor."""
    t = tempo(0.45)
    pulsos = np.zeros_like(t)
    for k in np.arange(0, 0.43, 1 / 70):
        i = int(k * SR)
        n = min(int(0.006 * SR), len(t) - i)
        pulsos[i:i + n] += np.exp(-np.arange(n) / (0.0015 * SR))
    estalo = biquad(ruido(0.45) * pulsos, "passa-banda", 2200, 1.0)
    motor = 0.15 * np.sin(2 * np.pi * 120 * t)
    forma = np.minimum(1, t / 0.01) * np.minimum(1, (0.45 - t) / 0.03)
    return (estalo + motor) * forma


def moeda():
    """Moeda: dinheiro que entra (+R$). Dois parciais metálicos, o segundo 60 ms depois."""
    t = tempo(0.7)

    def batida(f):
        return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.4 * t)) * env_exp(t, 0.18, 0.001)
    s = batida(1980)
    i = int(0.06 * SR)
    s[i:] += 0.9 * batida(2640)[:len(t) - i]
    return s


EFEITOS = {
    "clique": (clique, "clique seco de interface; seleção, toque"),
    "clique-suave": (clique_suave, "clique abafado; barra crescendo, foco, sublinhado"),
    "tecla": (tecla, "tecla mecânica; linha impressa, texto que entra"),
    "pop": (pop, "elemento ou etiqueta entrando"),
    "whoosh": (whoosh, "troca de cena (só nela)"),
    "whoosh-curto": (whoosh_curto, "zoom, elemento que desliza"),
    "subida": (subida, "riser de 3 s que culmina no fim; antecipa uma revelação"),
    "impacto-grave": (impacto_grave, "marca ou manchete pousando"),
    "sino": (sino, "confirmação, resultado positivo"),
    "ping": (ping, "número ou dado que acende"),
    "risco": (risco, "risco de caneta: sublinhado, círculo"),
    "impressora": (impressora, "comanda ou nota imprimindo"),
    "moeda": (moeda, "dinheiro que entra (+R$)"),
}


def gerar(pasta):
    pasta = Path(pasta)
    for nome, (funcao, _) in EFEITOS.items():
        s = funcao()
        s = s - np.mean(s)                                         # tira nível contínuo (DC)
        s = s * np.minimum(1, (len(s) - np.arange(len(s))) / (0.01 * SR)) ** 2   # fecha em 10 ms, sem estalo
        s = s / np.max(np.abs(s)) * 10 ** (-1 / 20)                # pico em -1 dBFS
        gravar_wav(pasta / f"{nome}.wav", s)
    (pasta / "CREDITOS.md").write_text(
        "# Efeitos sonoros\n\nSintetizados em código pelo `sintetizar_efeitos.py` da skill som-autoral: "
        "autoria própria, sem amostra de terceiros. Uso livre em qualquer circunstância (orgânico, YouTube, anúncio).\n",
        encoding="utf-8")


def conferir(pasta):
    """Cada efeito: existe, tem a duração esperada, não é silêncio, pico até -0,9 dBFS e fecha sem estalo."""
    from audio_base import ler_audio
    erros = []
    for nome, (funcao, _) in EFEITOS.items():
        arq = Path(pasta) / f"{nome}.wav"
        if not arq.exists():
            erros.append(f"{nome}: arquivo não gerado")
            continue
        a = ler_audio(arq)[:, 0]
        esperado = len(funcao()) / SR
        rms = np.sqrt(np.mean(a ** 2))
        if abs(len(a) / SR - esperado) > 0.01:
            erros.append(f"{nome}: {len(a) / SR:.3f} s, esperado {esperado:.3f} s")
        if rms < 10 ** (-40 / 20):
            erros.append(f"{nome}: quase silêncio (RMS {20 * np.log10(rms + 1e-12):.0f} dBFS)")
        if np.max(np.abs(a)) > 10 ** (-0.9 / 20):
            erros.append(f"{nome}: pico acima de -1 dBFS")
        if np.max(np.abs(a[-int(0.001 * SR):])) > 0.01:
            erros.append(f"{nome}: termina com estalo (amostra final {np.max(np.abs(a[-48:])):.3f})")
    return erros


if __name__ == "__main__":
    if "--lista" in sys.argv:
        for nome, (funcao, uso) in EFEITOS.items():
            print(f"{nome:14} {len(funcao()) / SR:4.2f} s  {uso}")
        sys.exit(0)
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    gerar(sys.argv[1])
    if "--conferir" in sys.argv:
        erros = conferir(sys.argv[1])
        if erros:
            sys.exit("NÃO BATE:\n- " + "\n- ".join(erros))
        print(f"OK: {len(EFEITOS)} efeitos gerados e conferidos em {sys.argv[1]}")
    else:
        print(f"{len(EFEITOS)} efeitos gerados em {sys.argv[1]}")
