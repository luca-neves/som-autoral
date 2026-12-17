---
name: som-autoral
description: Som de vídeo curto com autoria própria — sintetiza efeitos sonoros em código (clique, tecla, pop, whoosh, subida, impacto, sino, moeda, impressora, risco, ping), compõe música de fundo nota por nota amarrada às cenas, mixa com a narração (ducking, -14 LUFS) e confere loudness, pico e densidade. Use para efeito sonoro, sonoplastia, trilha, música de fundo, mixagem ou loudness de Reels, Shorts, YouTube e anúncio, principalmente quando a licença de som de biblioteca não cobre o uso.
license: MIT
metadata:
  version: 1.0.0
  author: luca-neves
---

# som-autoral: efeitos, trilha e mix

Som que a licença não deixa usar se cria. Sintetizado em código é autoria própria e vale em conteúdo orgânico,
YouTube e anúncio pago. Música de biblioteca de rede social costuma valer só no post orgânico: não serve para anúncio
nem para post impulsionado.

Scripts em `<skill>/scripts/` (`<skill>` = a pasta deste arquivo). Dependem só de numpy e de ffmpeg/ffprobe no PATH:

| Script | Faz | Rodar |
|---|---|---|
| `sintetizar_efeitos.py` | gera os 13 efeitos em WAV 48 kHz + `CREDITOS.md` | `python sintetizar_efeitos.py <pasta> --conferir` · `--lista` |
| `compor_trilha.py` | música de fundo a partir de `trilha.json` | `python compor_trilha.py trilha.json trilha.wav` |
| `mixar.py` | voz + música (abaixa na fala) + efeitos → WAV em -14 LUFS, stems, e troca o áudio do vídeo | `python mixar.py mix.json` |
| `conferir_som.py` | loudness, pico, densidade de efeitos, créditos, folga voz × música | `python conferir_som.py mix.json` |

O formato de cada json está no topo de cada script. Exemplo completo no repositório da skill:
`exemplos/vinheta/montar_vinheta.py` (batidas → efeitos, trilha amarrada às cenas, mix e conferência).

## Como fazer o som de um vídeo
1. **Batidas primeiro.** O som segue a imagem: liste as batidas (o que entra, cresce, troca de cena) com o tempo
   tirado do motor da animação, da mesma constante que move a tela, nunca digitado à mão. Um script por vídeo
   (como o `montar_vinheta.py`) monta `trilha.json` e `mix.json` a partir delas e chama os quatro scripts.
2. **Efeitos com parcimônia:** no máximo 0,85 por segundo; whoosh só em troca de cena ou zoom; volume linear
   0,15–0,35 (fica embaixo da voz). Um efeito por batida que importa, não por tudo que se mexe.
3. **Escolha pelo sentido:** clique-suave (barra crescendo, foco), clique (toque), tecla (linha impressa), pop
   (etiqueta entrando), risco (sublinhado, algo riscado), subida (antecipa revelação: comece 3 s antes, ou corte o
   começo com `inicio_no_arquivo`, para culminar na batida), moeda (+R$), ping (dado que acende), sino (resultado
   positivo), impressora (recibo, comanda), whoosh/whoosh-curto (troca de cena/zoom), impacto-grave (marca pousando).
4. **Trilha amarrada à história:** seções `calmo` → `anda` (a virada do roteiro) → `explica` (sem bumbo, a voz
   explica) → `fim` (acorde da tônica na marca). Progressão `otimista` para dica e resultado; `reflexiva` para
   alerta; `tensa` para erro ou prejuízo. 90–110 BPM em vídeo curto narrado.
5. **Mix:** música 17 dB abaixo da voz e -6 dB a mais enquanto fala; final em -14 LUFS, pico ≤ -1 dBTP.
6. **Confira e prove:** `conferir_som.py` precisa dar OK. Se mexer na conferência, mostre que ela pega o erro
   (ex.: `--musica` com o stem 12 dB mais alto tem de falhar).
7. **Diga o que não foi verificado:** os scripts medem; ninguém ouviu. Peça a quem vai publicar que ouça antes.

## Armadilhas
- Música calada de propósito (abertura em silêncio, pausa dramática): declare o trecho em `"musica_silencio":
  [[inicio, fim], ...]` no `mix.json`. Sem isso a conferência acusa "a música some nos respiros".
- Conferência de ritmo de imagem não escuta, e som não conserta buraco de movimento: confira os dois.
- Efeito longo (subida 3 s, sino 1,8 s) sobreposto à fala embola: mantenha volume baixo ou mova para o respiro.
- Novo efeito no kit: função em `sintetizar_efeitos.py`, entrada em `EFEITOS` e rodar `--conferir` (duração,
  silêncio, pico, estalo no fim). Pico em -1 dBFS por arquivo; o volume é do uso, no `mix.json`.
- Som de terceiro só quando não dá para sintetizar bem: licença conferida na página oficial no dia e anotada no
  `CREDITOS.md` da pasta de efeitos do vídeo.
- Windows: rode os scripts com `python -X utf8` para o resumo sair com os acentos certos no console.
