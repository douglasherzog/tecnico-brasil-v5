# Técnico Brasil

Jogo de técnico de futebol no navegador, em um único arquivo (`index.html`).

Você funda um clube no interior, começa na Série D e no estadual e tenta chegar à Série A, à Libertadores e à Copa do Mundo. Tem partidas ao vivo, tática, mercado, estaduais de todo o Brasil, copas nacionais do exterior, carreira pelo mundo, narração e compartilhamento.

## Como jogar

Abra o `index.html` no navegador. O progresso fica salvo no próprio navegador.

Fora do Claude, o diário de bordo (registro de erros) fica só no aparelho, e o download de arquivos usa o download normal do navegador.
A narração usa as vozes em português disponíveis no navegador e no dispositivo; a qualidade do timbre depende dessas vozes. Os efeitos de estádio são sintetizados localmente.

## Pastas

- `index.html`: fonte canônica e jogo completo (versão 5.0).
- `dev/`: blocos e scripts históricos de versões anteriores; essa cadeia não gera a versão 5.0 e não deve ser usada para atualizar `index.html`.
- `tests/`: testes com Playwright (simulação de temporadas, migração e persistência de saves, troca dos visuais da partida, narração e renderização offline dos efeitos sonoros em PC e celular; `tests/run_local.py` executa a suíte).

## Testes

Para executar a suíte localmente, instale as dependências e o Chromium do Playwright uma vez:

```powershell
python -m pip install -r requirements-test.txt
python -m playwright install chromium
```

Depois, rode os testes em desktop e celular:

```powershell
python tests/run_local.py
```

O GitHub Actions executa essa mesma suíte em cada push e pull request.
