"""Testes dos scripts da skill. Precisam de numpy e de ffmpeg/ffprobe no PATH.

Rodar da raiz do repositório:  python -m unittest discover -s testes -v
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "som-autoral" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from audio_base import SR, gravar_wav, ler_audio  # noqa: E402
import conferir_som  # noqa: E402
import sintetizar_efeitos  # noqa: E402


def rodar(script, *args):
    r = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def voz_falsa(duracao, falas):
    """Ruído filtrado em rajadas de sílaba nos trechos de fala: tem nível e pausas de voz, sem ser voz."""
    rng = np.random.default_rng(1)
    t = np.arange(int(duracao * SR)) / SR
    sinal = np.convolve(rng.standard_normal(len(t)), np.ones(12) / 12, mode="same")
    envelope = np.zeros_like(t)
    for ini, fim in falas:
        dentro = (t >= ini) & (t < fim)
        envelope[dentro] = 0.6 + 0.4 * np.sin(2 * np.pi * 4 * t[dentro]) ** 2   # ~4 sílabas por segundo
    return sinal * envelope


class TestSom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="teste-som-"))
        cls.dur = 10.0
        codigo, saida = rodar("sintetizar_efeitos.py", cls.tmp / "efeitos", "--conferir")
        assert codigo == 0, saida
        trilha = {"duracao": cls.dur, "bpm": 100, "tonica": 62, "progressao": "otimista",
                  "secoes": [{"inicio": 0, "estilo": "calmo"}, {"inicio": 5, "estilo": "anda"}]}
        (cls.tmp / "trilha.json").write_text(json.dumps(trilha), encoding="utf-8")
        codigo, saida = rodar("compor_trilha.py", cls.tmp / "trilha.json", cls.tmp / "trilha.wav")
        assert codigo == 0, saida
        gravar_wav(cls.tmp / "voz.wav", voz_falsa(cls.dur, [(1.0, 4.0), (5.5, 8.5)]) * 0.5)

    def montar(self, nome, **extra):
        """Grava um mix.json com voz, música e 4 efeitos, roda o mixar.py e devolve o caminho do json."""
        cfg = {"base": ".", "duracao": self.dur, "voz": {"arquivo": "voz.wav", "inicio": 0},
               "musica": {"arquivo": "trilha.wav"}, "efeitos_pasta": "efeitos",
               "efeitos": [{"evento": f"e{i}", "tempo": 1.0 + 2 * i, "efeito": "pop", "volume": 0.2}
                           for i in range(4)],
               "saida": f"{nome}.wav", "stems": f"stems-{nome}", "alvo_lufs": -14}
        cfg.update(extra)
        caminho = self.tmp / f"{nome}.json"
        caminho.write_text(json.dumps(cfg), encoding="utf-8")
        codigo, saida = rodar("mixar.py", caminho)
        self.assertEqual(codigo, 0, saida)
        return caminho

    def test_efeitos_sao_reproduziveis(self):
        rodar("sintetizar_efeitos.py", self.tmp / "efeitos-2")
        for wav in (self.tmp / "efeitos").glob("*.wav"):
            self.assertEqual(wav.read_bytes(), (self.tmp / "efeitos-2" / wav.name).read_bytes(), wav.name)

    def test_cada_efeito_passa_na_conferencia(self):
        self.assertEqual(sintetizar_efeitos.conferir(self.tmp / "efeitos"), [])

    def test_trilha_tem_a_duracao_e_o_pico_pedidos(self):
        a = ler_audio(self.tmp / "trilha.wav")
        self.assertAlmostEqual(len(a) / SR, self.dur, delta=0.05)
        self.assertAlmostEqual(20 * np.log10(np.max(np.abs(a))), -6.0, delta=0.2)

    def test_mix_normal_confere(self):
        erros, resumo = conferir_som.conferir(self.montar("normal"))
        self.assertEqual(erros, [], resumo)

    def test_musica_alta_reprova(self):
        caminho = self.montar("alta")
        stem = ler_audio(self.tmp / "stems-alta" / "musica.wav")
        gravar_wav(self.tmp / "musica-alta.wav", stem * 10 ** (12 / 20))
        erros, _ = conferir_som.conferir(caminho, self.tmp / "musica-alta.wav")
        self.assertTrue(any("abaixo da voz" in e for e in erros), erros)

    def test_efeitos_demais_reprova(self):
        efeitos = [{"evento": f"e{i}", "tempo": 0.5 + i * 0.5, "efeito": "pop", "volume": 0.2} for i in range(18)]
        erros, _ = conferir_som.conferir(self.montar("poluido", efeitos=efeitos))
        self.assertTrue(any("efeitos por segundo" in e for e in erros), erros)

    def test_silencio_de_proposito_so_passa_declarado(self):
        caminho = self.montar("silencio")
        stem = ler_audio(self.tmp / "stems-silencio" / "musica.wav")
        stem[int(4.0 * SR):int(5.5 * SR)] = 0            # música calada no respiro entre as falas
        gravar_wav(self.tmp / "musica-calada.wav", stem)
        erros, _ = conferir_som.conferir(caminho, self.tmp / "musica-calada.wav")
        self.assertTrue(any("some nos respiros" in e for e in erros), erros)
        cfg = json.loads(caminho.read_text(encoding="utf-8"))
        cfg["musica_silencio"] = [[4.0, 5.5]]
        caminho.write_text(json.dumps(cfg), encoding="utf-8")
        erros, _ = conferir_som.conferir(caminho, self.tmp / "musica-calada.wav")
        self.assertEqual(erros, [])


if __name__ == "__main__":
    unittest.main()
