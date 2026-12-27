# Arquitetura v0.2

Tkinter controla seleção, sessão, cronômetro, gravação e revisão de texto. A interface nunca executa STT, TTS ou API na própria thread: resultados chegam por fila de eventos com identificador de geração para descartar respostas de sessões encerradas.

Fluxo: Maritaca (API) → pergunta → Kokoro ONNX (CPU) → fim da reprodução → captura PCM16 mono em RAM pelo SoundDevice → encerramento manual da gravação → Whisper.cpp (Vulkan) → texto editável → envio manual → próximo turno. A gravação e a síntese não executam em paralelo; não há transcrição contínua nem envio automático.

`native/stt_runner.cpp` usa a API Whisper C. Um processo nativo residente é criado sob demanda na primeira resposta e reutilizado na sessão. Mensagens têm um cabeçalho de texto e PCM binário; resultados retornam em uma linha JSON. O subprocesso possui stderr separado (diagnóstico mantido em memória) e é destruído no encerramento. Falha nativa/time-out invalida o contexto; tentar novamente cria outro. Em Vulkan, exigimos o backend e a GPU esperada nos logs, sem fallback silencioso. CPU pode ser configurada explicitamente. O script setup_stt.sh vincula à biblioteca nativa do laboratório; o executável e os links para pesos não entram no Git.

Whisper Small Q5_1, Vulkan, duas threads, contexto de áudio padrão, greedy best_of=1, idioma explícito e sem reaproveitar texto prévio são os padrões. Escolhidos com base nos benchmarks do i5-7200U + 930MX de 2 GiB. Na rodada de streaming residente, duas amostras com contexto integral no Small apresentaram latência média de 10,36 s e WER de 14,72%; janelas de 10 s reduzidas tiveram 1,49 s de atraso simulado ao final, mas WER de 33,72%. Portanto não integramos streaming nem contexto reduzido agora. Os números não são garantia para novas gravações.

`interviewer.py` monta o contexto e `llm.py` encapsula o provedor; o histórico integral é reenviado a cada turno, aumentando o consumo de tokens.

`session.py` persiste snapshots atomizados por arquivo JSON/Markdown em diretório privado XDG. O limite da entrevista é cooperativo: termina ao enviar a última resposta ou clicar Encerrar. Há limite de duração por gravação separado. Gravações bem-sucedidas são descartadas; falhas são preservadas em RAM para tentar novamente. Não há recuperação de sessão após interrupção além dos arquivos persistidos; gravações não persistem em caso de encerramento.

Não há armazenamento permanente de áudio, transmissão de PCM, análise automática ou servidor de rede local. O app usa apenas o provedor Maritaca para perguntas.
