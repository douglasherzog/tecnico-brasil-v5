# Técnico Brasil

Jogo de técnico de futebol no navegador, com o jogo principal em `index.html`.

Você funda um clube no interior, começa na Série D e no estadual e tenta chegar à Série A, à Libertadores e à Copa do Mundo. Tem partidas ao vivo, tática, mercado, estaduais de todo o Brasil, copas nacionais do exterior, carreira pelo mundo, narração e compartilhamento.

## Como jogar

Abra o `index.html` no navegador. O progresso fica salvo no próprio navegador.

Fora do Claude, o diário de bordo (registro de erros) fica só no aparelho, e o download de arquivos usa o download normal do navegador.
A narração usa por padrão as vozes disponíveis no aparelho. Opcionalmente, pode usar uma voz neural ElevenLabs por um Cloudflare Worker. Os efeitos originais de estádio são arquivos locais; sem o pacote gerado, o jogo mantém os sons sintetizados como alternativa.

## Pastas

- `index.html`: fonte canônica e jogo completo (versão 5.0).
- `arquivo/`: material histórico das versões 4.x (antiga pasta `dev/` e testes avulsos antigos), só para consulta; não é usado pelo jogo nem pelos testes.
- `assets/audio/`: manifesto e efeitos locais opcionais do estádio.
- `audio-tools/`: gerador do pacote de efeitos originais via ElevenLabs.
- `audio-worker/`: proxy seguro de narração neural para Cloudflare Workers.
- `tests/`: suíte oficial de testes com Playwright (simulação de temporadas, migração e persistência de saves, troca dos visuais da partida, narração e renderização offline dos efeitos sonoros em PC e celular; `tests/run_local.py` executa a suíte).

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

## Áudio neural e pacote de estádio

O jogo é estático no GitHub Pages; por isso, a chave ElevenLabs nunca deve ser colocada no `index.html`, no manifesto, nem enviada pelo chat. Para ativar a narração neural:

1. Crie uma conta/chave na ElevenLabs e um Worker na Cloudflare.
2. No Cloudflare, configure o segredo `ELEVENLABS_API_KEY` e o ID da voz `ELEVENLABS_VOICE_ID`. Também é possível usar `wrangler` no PowerShell:

   ```powershell
   cd audio-worker
   npx wrangler login
   npx wrangler secret put ELEVENLABS_API_KEY
   npx wrangler secret put ELEVENLABS_VOICE_ID
   npx wrangler deploy
   ```

3. `audio-worker/wrangler.toml` limita o acesso ao domínio GitHub Pages configurado e a 20 chamadas por minuto por IP. Se o binding `TTS_LIMITER` conflitar com outro Worker da conta, escolha um `namespace_id` numérico ainda não usado. Em um fork ou domínio próprio, atualize também `ALLOWED_ORIGIN`.
4. No jogo, abra **Narração e som**, selecione **Neural online**, informe a URL do Worker terminada em `/tts` e salve. O texto dos lances será enviado ao Worker/ElevenLabs e pode consumir créditos; a chave permanece no Worker. A voz do dispositivo segue disponível como alternativa.

Para criar efeitos originais de torcida, vaias, aplausos, ola, bandinha, sinalizador e campo, gere o pacote localmente com a chave disponível apenas no ambiente do seu terminal. No PowerShell:

```powershell
$secret = Read-Host "Chave ElevenLabs" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $env:ELEVENLABS_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    node audio-tools\generate-sound-pack.mjs
} finally {
    Remove-Item Env:\ELEVENLABS_API_KEY -ErrorAction SilentlyContinue
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    $secret.Dispose()
}
```

O gerador aceita IDs de sons como argumentos para criar apenas alguns efeitos primeiro, por exemplo `node audio-tools\generate-sound-pack.mjs crowd_cheer crowd_boo`. Os arquivos MP3 e o manifesto são salvos em `assets/audio/`; revise os termos de uso do provedor antes de publicar os arquivos. Nunca versione a chave.

Testes específicos do Worker: `node --test audio-worker\test\index.test.mjs`. A suíte Playwright também verifica a solicitação, reprodução e interrupção da narração neural com respostas simuladas, sem chamar serviços externos.
