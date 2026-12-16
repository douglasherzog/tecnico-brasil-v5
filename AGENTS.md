# AGENTS.md — Técnico Brasil

Instruções para assistentes de IA (OpenCode, Claude Code e outros) que editarem este repositório.

## O que é
Jogo de técnico de futebol no navegador. O jogador funda um clube e tenta chegar à Série A, à Libertadores e à Copa do Mundo. A versão atual é a **5.0**, toda no `index.html`.

## Regras importantes
- **Fonte única:** o jogo completo fica no `index.html`. Não use nada de `arquivo/` para atualizar o jogo. `arquivo/` é só histórico das versões 4.x e não é usado pelo jogo nem pelos testes.
- **Sem build e sem dependências no jogo:** o `index.html` roda abrindo o arquivo no navegador. As dependências de teste ficam só em `requirements-test.txt`.
- **Progresso salvo no navegador:** saves e migrações de versão são sensíveis. Qualquer mudança no formato dos dados precisa de migração e teste em `tests/`.
- **Narração:** usa vozes do aparelho por padrão. A voz neural ElevenLabs é opcional, via `audio-worker/` (Cloudflare Worker). Nunca coloque chaves de API no código.

## Estrutura
- `index.html`: jogo completo (versão 5.0).
- `tests/`: suíte oficial com Playwright (simulação de temporadas, migração de saves, trocas visuais da partida, narração e sons, em desktop e celular).
- `audio-tools/`: gerador do pacote de efeitos de estádio via ElevenLabs.
- `audio-worker/`: proxy seguro de narração neural.
- `assets/audio/`: manifesto e efeitos locais opcionais.
- `thumb.jpg`: imagem de capa.

## Testes
Antes de terminar qualquer mudança, rode a suíte:

```powershell
python -m pip install -r requirements-test.txt
python -m playwright install chromium
python tests/run_local.py
```

O GitHub Actions roda a mesma suíte a cada push e pull request. Se algum teste quebrar, corrija a causa, sem remover o teste.

## Publicação
- O repositório usa GitHub Pages (`.nojekyll` presente). **Push no `main` publica o jogo.**

## Antes de terminar
1. Rodar `python tests/run_local.py` e confirmar que passou.
2. Resumir para o Douglas o que mudou e os resultados dos testes.
