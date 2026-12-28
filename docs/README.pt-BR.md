# Interview Lab

**Treine sua comunicação para entrevistas de emprego em português e inglês.**

Simulador desktop de entrevistas que utiliza Maritaca Sabiá-5 para gerar perguntas adaptadas à vaga e às suas respostas. Ouça o entrevistador, responda falando, confira a transcrição e envie. A voz e a transcrição são processadas localmente.

[English README](../README.md) · [Versões para download](https://github.com/peddrinn/interview-lab/releases) · [Enviar feedback](https://github.com/peddrinn/interview-lab/issues)

> **Versão beta 0.3:** o fluxo Vulkan original foi testado em um notebook Linux de baixo desempenho. Windows, instalação portátil e seleção automática da GPU são novidades que precisam de testes reais. Aguarde a publicação da Release v0.3.0 e seus arquivos CPU antes de instalar pelo caminho simplificado.

## Requisitos

- Windows 10/11 x64 ou Linux moderno x86-64 (binário Linux produzido no Ubuntu 24.04; sistemas mais antigos podem exigir compilação).
- Microfone, fones/alto-falantes, internet e aproximadamente 2 GB livres. Recomendamos pelo menos 8 GB de RAM.
- Uma chave própria da [Maritaca](https://docs.maritaca.ai/). A API pode ter custo; STT e TTS não consomem créditos dela.
- [uv](https://docs.astral.sh/uv/getting-started/installation/) uma única vez.
- GPU Vulkan é opcional; também funciona em CPU, com maior latência. Sem garantia de tempo real. Não precisa do CUDA para Vulkan.

## Instalação — Windows

1. Acesse [Releases](https://github.com/peddrinn/interview-lab/releases) e baixe **Source code (zip)** da v0.3.0. Extraia em uma pasta gravável.
2. Instale o uv uma vez, pelo PowerShell ou Terminal:

   ```powershell
   winget install --id astral-sh.uv -e
   ```

   Feche o terminal depois da instalação.
3. Abra a pasta extraída e dê dois cliques em **install.cmd**. Aguarde o download e a instalação.
4. Dê dois cliques em **start.cmd**.

O instalador prepara Python 3.11, ambiente, modelos do Kokoro/Whisper e binários da release. Não precisa instalar compilador para usar uma release já publicada. Se ocorrer erro de DLL, consulte o [Microsoft Visual C++ Redistributable x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).

## Instalação — Linux

Baixe/extraia o código da release correspondente, ou clone usando Git:

```bash
git clone --branch v0.3.0 https://github.com/peddrinn/interview-lab.git
cd interview-lab
```

Instale o uv seguindo o [guia oficial](https://docs.astral.sh/uv/getting-started/installation/). Se faltar PortAudio/eSpeak:

| Distribuição | Comando |
|---|---|
| Ubuntu / Debian | `sudo apt install libportaudio2 espeak-ng` |
| Fedora | `sudo dnf install portaudio espeak-ng` |
| openSUSE Tumbleweed | `sudo zypper install libportaudio2 espeak-ng` |

Na pasta extraída:

```bash
bash install.sh
bash start.sh
```

Se o Vulkan e o binário correspondente estiverem disponíveis, o instalador prepara o runner GPU além do CPU. Caso contrário, CPU continua disponível. O instalador não altera seus drivers. Instalação manual/desenvolvimento: [INSTALLATION.md](INSTALLATION.md).

## Como fazer uma entrevista

1. Abra **Configurações**, cole sua chave da Maritaca e selecione Automático, CPU ou GPU Vulkan. Salve.
2. Escolha um JSON de entrevista, idioma, voz e duração. Os exemplos em `interviews/` funcionam como ponto de partida.
3. Clique **Iniciar entrevista**. Aguarde o áudio da pergunta terminar.
4. Clique **Gravar resposta** ou pressione F8 dentro da janela; clique/pressione de novo para terminar.
5. Revise a transcrição e clique **Enviar resposta**. A aplicação não envia automaticamente.
6. Ao encerrar, clique **Abrir sessões** para encontrar o histórico JSON e Markdown.

Para entrevistas específicas, faça uma cópia privada do [template](../interviews/template.json) e adapte à descrição da vaga. Veja o [prompt](../prompts/interview_generator.md) e o [esquema](INTERVIEW_SCHEMA.md).

## Privacidade

O áudio fica em RAM e não é enviado à Maritaca. O texto do plano e das respostas enviadas é usado pela API para gerar perguntas; não é um aplicativo totalmente offline. A chave fica no arquivo privado de preferências, sem criptografia (ou na variável de ambiente/.env legados). Não compartilhe chaves nem informações confidenciais.

Sessões novas ficam fora do Git: no Linux, `~/.local/share/interview-lab/sessions/` (ou XDG_DATA_HOME); no Windows, `%LOCALAPPDATA%\interview-lab\sessions\`. O botão Abrir sessões funciona nos dois sistemas. Não há telemetria.

## Feedback

Ajude a amadurecer a aplicação! Se tiver problemas ou sugestões, abra uma [issue](https://github.com/peddrinn/interview-lab/issues/new) com sistema operacional, CPU, GPU, modo STT, passos e mensagens de erro relevantes. Não envie chave da API nem entrevistas pessoais.

**Licença:** MIT. Os modelos e serviços terceiros seguem suas próprias licenças/termos; veja os créditos no [README principal](../README.md).
