# som-autoral

Skill de agente que faz o som de um vídeo curto sem nenhum arquivo de terceiro: efeitos sonoros sintetizados em código, música de fundo composta nota por nota e mixagem final em -14 LUFS, com uma conferência que reprova o que está fora do padrão.

Serve para Reels, Shorts, YouTube e anúncio. Como tudo é gerado por código, o som é de autoria de quem roda os scripts e não depende da licença de uma biblioteca de áudio, que muitas vezes vale para post orgânico e não para anúncio pago.

Funciona no Claude Code e em qualquer agente que leia o formato [Agent Skills](https://agentskills.io) (`SKILL.md`).

## Exemplo: vinheta de 12 segundos

[`exemplos/vinheta/saida/vinheta.mp3`](exemplos/vinheta/saida/vinheta.mp3) foi gerado inteiro pelos scripts, a partir de nove batidas de uma animação imaginada: barras crescendo, troca para um recibo que imprime, valor economizado e a marca pousando.

![Espectrograma da vinheta: efeitos curtos nas batidas, o ruído subindo antes da marca aos 9,6 s e o acorde final](exemplos/vinheta/saida/espectrograma.png)

No espectrograma dá para ver cada efeito na sua batida: os cliques das barras até 1,2 s, o whoosh da troca de cena aos 4 s, a subida de 3 s que culmina na marca aos 9,6 s e o acorde final.

```
python exemplos/vinheta/montar_vinheta.py              # gera efeitos, trilha e o mix
python exemplos/vinheta/montar_vinheta.py --conferir
-14.2 LUFS · pico -1.5 dBTP · 10 efeitos (0.83/s)
OK: o som confere
```

## O que tem dentro

| Script | Faz |
|---|---|
| `sintetizar_efeitos.py` | 13 efeitos (clique, clique-suave, tecla, pop, whoosh, whoosh-curto, subida, impacto-grave, sino, ping, risco, impressora, moeda), cada um com pico em -1 dBFS e fim sem estalo, e um `CREDITOS.md` com a origem |
| `compor_trilha.py` | piano elétrico, baixo, bumbo, palma e chimbal em seções (`calmo`, `anda`, `explica`, `fim`) que mudam junto com o roteiro, em três progressões |
| `mixar.py` | voz, música e efeitos; a música fica 17 dB abaixo da voz, medida em LUFS, e abaixa mais 6 dB enquanto alguém fala; saída em -14 LUFS e troca do áudio do vídeo sem recodificar a imagem |
| `conferir_som.py` | loudness ±1 LU, pico real até -1 dBTP, no máximo 0,85 efeito por segundo, efeitos dentro do vídeo, créditos presentes, música pelo menos 15 dB abaixo da voz e sem sumir nos respiros |

Mesma entrada, mesmo som: os ruídos usam semente fixa. O `SKILL.md` traz as regras de uso (qual efeito para cada tipo de batida, quantos por segundo, como amarrar a trilha à história).

## Testes

Sete testes, com ffmpeg no PATH:

```
python -m unittest discover -s testes -v
```

Eles conferem que os efeitos saem idênticos a cada execução, que a trilha tem a duração e o pico pedidos, que um mix normal passa e que a conferência reprova três erros plantados: música 12 dB alta demais, efeitos demais por segundo e música que some sem ter sido declarada como silêncio proposital. Os sinais de voz dos testes são ruído com ritmo de sílaba, gerados na hora.

## Requisitos

Python (testado no 3.12), numpy e ffmpeg/ffprobe no PATH. No Windows, rode com `python -X utf8` para os acentos do resumo saírem certos no console.

## Instalação

Pelo CLI [`skills`](https://skills.sh), em qualquer agente compatível:

```
npx skills add luca-neves/som-autoral
```

No Claude Code, como plugin:

```
/plugin marketplace add luca-neves/som-autoral
/plugin install som-autoral@som-autoral
```

Ou copie `skills/som-autoral/` para `~/.claude/skills/`.

## Licença

MIT. O som gerado pelos scripts é de quem os roda.
