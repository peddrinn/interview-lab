# Interview Lab v0.2

Simulador desktop bilíngue de entrevistas com captura de microfone integrada, **Whisper.cpp local** (Vulkan), Kokoro ONNX local e Maritaca S5 online. Não exige Arara, conta adicional, banco de dados ou servidor STT. Interface Tkinter.

## Atualização a partir do MVP (openSUSE Tumbleweed)

Não é preciso reinstalar o Kokoro, Python, driver ou CUDA se a versão anterior já funciona. Na raiz deste repositório, sincronize o ambiente existente:

~~~bash
uv sync --locked
~~~

As dependências Python permanecem as mesmas. Recomendado Python 3.11 (também suporta 3.12).

Em seguida, **reutilize a compilação e os modelos do STT Benchmark Lab já testados**. Informe a raiz que contém `whisper.cpp/`, `build-vulkan/` e `models/`:

~~~bash
bash scripts/setup_stt.sh "/run/media/pedro/Dados/Projetos/stt-bench"
~~~

O script compila somente o pequeno worker C++, vincula o run-time à biblioteca `libwhisper.so` existente e cria links simbólicos dos modelos disponíveis para `models/`. Não altera o laboratório, não sobrescreve modelos existentes e não baixa nenhum peso. O executável gerado é `native/bin/stt-runner-vulkan`. Se mover o laboratório, execute o script novamente ou corrija os links de modelos.

### Teste STT independente da API (opcional)

~~~bash
uv run python scripts/check_stt.py "/run/media/pedro/Dados/Projetos/stt-bench/samples/pt_30.wav" --language pt
~~~

Para inglês, use en_30.wav e --language en. Exibe o backend, tempos e texto no terminal; não grava dados.

### Primeira instalação (sem o laboratório)

1. Instale [uv](https://docs.astral.sh/uv/getting-started/installation/), dependências de áudio/TTS e Tk. No Tumbleweed: `sudo zypper install libportaudio2 espeak-ng`. Verifique Tk com `uv run python -m tkinter`.
2. Na raiz, execute `bash scripts/setup.sh`, que prepara Python, ambiente, Kokoro e .env. Preencha MARITACA_API_KEY no .env; consulte [documentação da Maritaca](https://docs.maritaca.ai/) se necessário.
3. Para montar um laboratório nativo fora do repositório, instale as ferramentas de compilação `git cmake gcc-c++ make curl vulkan-devel shaderc spirv-headers vulkan-tools` pelo zypper (caso ausentes). O Whisper.cpp precisa de Vulkan, glslc e SPIRV-Headers para compilar o backend. Não instale CUDA para Vulkan.
4. Reutilize o laboratório anterior ou crie um separado com o commit que foi testado no notebook:

~~~bash
mkdir -p ~/stt-bench
cd ~/stt-bench
git clone https://github.com/ggml-org/whisper.cpp.git
git -C whisper.cpp checkout c331e9ca30b539cb5104150cabd654b6d6cd011c
cmake -S whisper.cpp -B build-vulkan -DGGML_VULKAN=ON -DGGML_CUDA=OFF -DBUILD_SHARED_LIBS=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build-vulkan --config Release --target whisper -j2
mkdir -p models
curl -fL --retry 2 -o models/ggml-small-q5_1.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin
~~~

5. Volte à raiz do Interview Lab e execute `bash scripts/setup_stt.sh ~/stt-bench`. Confira `vulkaninfo --summary` e ajuste a seleção GPU se necessário. Não precisa da versão do Buzz/Flatpak.

## Iniciar

~~~bash
uv run interview-lab
~~~

1. Importe o JSON da vaga e selecione idioma, voz e duração.
2. Inicie a entrevista, aguarde a pergunta e o áudio do Kokoro.
3. Clique **Gravar resposta** (ou solte F8 sobre a janela). Fale naturalmente. A gravação só começa depois que o áudio do entrevistador termina.
4. Clique **Finalizar gravação** ou solte F8 novamente. A pergunta continua disponível em texto enquanto o reconhecimento acontece em um worker separado.
5. A transcrição aparecerá no campo editável. Você pode corrigir, digitar, gravar complemento e então clicar **Enviar resposta**. Nenhum texto é enviado automaticamente.
6. Se o STT falhar, o áudio é mantido em RAM para tentar transcrever novamente; você também pode digitar uma resposta. Ao iniciar nova gravação, enviar ou encerrar, a gravação não transcrita será descartada mediante confirmação. Áudio bem-sucedido é descartado automaticamente.
7. Encerrar salva a sessão. Se ocorrer erro de API, use Tentar pergunta novamente; se o áudio TTS falhar, leia a pergunta na interface. A gravação permanece disponível se o TTS falhar. O botão Encerrar fica bloqueado durante captura/transcrição para evitar perda acidental; fechar a janela durante esse estado pede confirmação.

F8 funciona somente dentro da janela do app. A entrada manual continua disponível quando STT não está configurado. O aplicativo não registra atalhos globais. O tempo da sessão é cooperativo: a próxima pergunta não é solicitada após o limite e nunca há corte da fala por esse cronômetro. Cada gravação tem limite separado, configurável (padrão 300 s) para limitar uso de RAM.

## Configuração STT

Em config.toml, seção [stt]:

| Chave | Padrão | Uso |
|---|---|---|
| backend | vulkan | Vulkan GPU; cpu é alternativa explícita |
| model | models/ggml-small-q5_1.bin | Modelo GGML multilíngue |
| vulkan_device | 1 | Índice físico no GGML da máquina testada |
| gpu_name | NVIDIA GeForce 930MX | Nome parcial esperado (validação conservadora nos logs) |
| threads | 2 | Threads de processamento |
| timeout | 600 | Timeout por mensagem do worker |
| max_record_seconds | 300 | Limite de uma resposta (1 a 600 s) |
| device | "" | Dispositivo padrão; pode ser ID ou nome aceito pelo SoundDevice |

O motor valida que o log mostra Vulkan e somente a GPU esperada quando gpu_name estiver preenchido. Se houver uma única placa e outra ordem de enumeração, ajuste vulkan_device; ajuste gpu_name para hardware diferente. Não há fallback silencioso para CPU. Para CPU deliberado, execute `bash scripts/setup_stt.sh /caminho/stt-bench cpu` (build-cpu deve existir) e altere backend = "cpu". O binário é escolhido pelo backend, salvo se você fornecer runner explicitamente.

Para alternar modelo, altere model no TOML com o aplicativo fechado. O Small Q5_1 é padrão por equilíbrio comprovado entre precisão e latência. O Turbo Q5_0 e outros modelos podem ser selecionados, mas o Turbo foi muito mais lento na 930MX. Não usa streaming, VAD ou redução do contexto de áudio, pois os testes mostraram degradação de precisão. No início da primeira transcrição o worker carrega o peso e o mantém residente até a sessão terminar. Cada resposta usa contexto padrão, sem levar texto reconhecido de outra resposta.

O microfone é capturado em PCM16 mono, 16 kHz. Se a taxa não for suportada diretamente, usa a taxa nativa do dispositivo e reamostra com audioop localmente (por isso a versão Python suportada é 3.11/3.12). Para listar dispositivos:
~~~bash
uv run python -c "import sounddevice as sd; print(sd.query_devices())"
~~~

## Privacidade e Git

Novas sessões JSON/Markdown ficam em `$XDG_DATA_HOME/interview-lab/sessions/` ou `~/.local/share/interview-lab/sessions/` quando a variável não está configurada de forma absoluta. A aplicação exibe o caminho salvo no encerramento. Arquivos novos têm permissão 0600. Sessões antigas no diretório sessions/ permanecem intactas e ignoradas pelo Git. Não há migração automática.

O áudio da resposta existe apenas em RAM e não é enviado à API ou salvo em disco pelo aplicativo. A descrição da vaga, o contexto profissional e o texto enviado em cada resposta são transmitidos à Maritaca; não inclua informações confidenciais. TTS e STT são locais, geração de perguntas requer internet.

O .gitignore protege .env, models/, sessions/, native/bin/, entrevistas pessoais (exceto templates versionados), recordings/ e resultados do benchmark. O Git não ignora arquivos previamente rastreados: evite alterar exemplos públicos com informações reais e verifique antes do push:

~~~bash
git status --short --ignored sessions/ models/ interviews/ native/bin/
git ls-files sessions/ models/ interviews/ native/bin/
git diff --cached --name-only
~~~

Guarde a chave em .env e seus JSON personalizados fora ou sob interviews/private/.

## Desenvolvimento

~~~bash
uv run python -m unittest discover -s tests -v
~~~

O módulo recorder.py captura dados locais, stt.py controla o processo C++ residente, ui.py coordena o fluxo, e paths.py resolve os diretórios privados. Não há dependências Python novas no v0.2. Os testes validam o protocolo com um runner simulado; teste real da GUI, microfone, API e áudio depende do notebook. Consulte docs/ARCHITECTURE.md.
