# Interview Lab

MVP desktop para entrevistas adaptativas em inglês e português brasileiro. Arara externo, Maritaca S5 online, Kokoro ONNX local. Nenhum banco de dados.

## Instalação (openSUSE Tumbleweed)

1. Instale uv (https://docs.astral.sh/uv/getting-started/installation/) e dependências do sistema. `sudo zypper install libportaudio2 espeak-ng` (confirme nomes com `zypper search` caso necessário). Tk deve estar disponível no Python escolhido; teste com `uv run python -m tkinter` após sincronizar. Se o Python gerenciado não tiver Tk, use uma instalação Python 3.11/3.12 com Tk correspondente.
2. Na raiz do projeto execute `bash scripts/setup.sh`. Baixa Python, bibliotecas e pesos de voz. Se o teste Tk falhar, corrija-o e execute novamente. Os downloads exigem internet e espaço em /home.
3. Crie uma chave na plataforma Maritaca e preencha `MARITACA_API_KEY` no `.env`. Confira o identificador do S5 e endpoint em https://docs.maritaca.ai/; ajuste `config.toml` se necessário. A API é paga por consumo.
4. Execute `uv run interview-lab` sempre a partir da raiz do repositório.
5. Instale/configure Arara separadamente no GNOME. Teste o ditado nos dois idiomas no campo de resposta. A aplicação não registra atalhos globais.

## Uso
Importe um JSON de `interviews/` ou gere um novo com `prompts/interview_generator.md`. Escolha idioma, voz e duração. Inicie, aguarde a pergunta e o áudio, dite com Arara e envie manualmente. Repita a pergunta se necessário. Ao atingir o limite, envie a resposta final ou encerre; não há corte da fala. Encerrar salva também um rascunho digitado. Em caso de erro de API use Tentar pergunta novamente (a resposta anterior já está salva). Em caso de erro de áudio, a pergunta continua disponível em texto. Sessões são gravadas incrementalmente em `sessions/` em JSON e Markdown. Envie o JSON ao ChatGPT para avaliação com contexto.

## Privacidade
A descrição da vaga, contexto do candidato e respostas são enviados à Maritaca. Não inclua dados confidenciais. O áudio não é gravado por este aplicativo. `.env`, sessões, pesos e `interviews/private/` são ignorados pelo Git; coloque configurações pessoais nessa última pasta. Não publique chaves. O áudio TTS é local, mas a entrevista requer internet.

## Desenvolvimento
`PYTHONPATH=src python -m unittest discover -s tests -v` ou `uv run python -m unittest discover -s tests -v`. Consulte docs/. Não há integração direta com Arara, avaliação automática, gravação ou suporte Ollama nesta versão. Teste real da API, áudio e GUI é necessário no equipamento alvo. As versões de dependências são intervalos; preserve o uv.lock gerado localmente para reprodutibilidade.
