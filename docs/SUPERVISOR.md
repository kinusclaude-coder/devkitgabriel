# Supervisor de cumprimento de instruções

O Supervisor responde a uma pergunta: **o agente de IA fez de verdade o que mandaram?**

Ele observa, avalia, documenta e informa. Não comanda, não corrige, não aprova, não reprova e não controla nenhum agente. Quem decide o que fazer com o relatório é o orquestrador/juiz (Opus).

Código em `supervisor/`, testes em `tests/`, exemplos em `config/supervisor/` e `docs/exemplos-supervisor/`.

---

## 1. O que o Supervisor faz

1. Lê as instruções que o agente recebeu (tarefa, Skills, regras do projeto) e cadastra cada uma separadamente.
2. Junta provas **independentes** do agente:
   - **terminal e processo:** saída, código de saída, interrupção;
   - **eventos da ferramenta:** comandos executados, arquivos escritos, início e fim da sessão (Claude Code e OpenCode);
   - **sistema de arquivos:** foto da pasta antes e depois (criados, modificados, apagados);
   - **Git:** `status`, `diff`, linhas acrescentadas e removidas.
3. Lê o relatório do próprio agente **só como informação complementar** e confere cada afirmação contra as provas.
4. Dá uma situação para cada instrução e gera relatório em JSON e em Markdown.

## 2. O que o Supervisor NÃO faz

- Não muda a tarefa nem reescreve instruções (o manifesto e os arquivos de tarefa só são lidos).
- Não corrige código e não escreve na pasta do projeto observado.
- Não repete tarefas que falharam e não chama outro agente.
- Não aprova nem reprova implementações. O código de saída do Supervisor nunca significa aprovação.
- Não bloqueia o agente: não impõe tempo limite, não encerra o processo, e o gancho do Claude Code sempre termina com sucesso, sem escrever nada para o agente.
- Não muda as decisões do orquestrador, não substitui o juiz Opus e não toma decisões de arquitetura.

Os testes da classe `TestNaoInterfere` conferem essas garantias.

## 3. Situações de cada instrução

| Situação (JSON) | No relatório | Quando |
|---|---|---|
| `CUMPRIU` | Cumpriu | Há prova independente de que a instrução foi seguida. |
| `NAO_CUMPRIU` | Não cumpriu | Há prova de violação, ou da falta de algo obrigatório. |
| `SEM_PROVA` | Sem prova suficiente | As provas disponíveis não bastam para afirmar nem negar. **Não é** descumprimento. |
| `NAO_SE_APLICA` | Não se aplica | A instrução não vale para esta execução. |

A afirmação do agente **nunca** basta para `CUMPRIU`. Se a única "prova" é o agente dizendo que fez, o resultado é `SEM_PROVA`.

Cada prova diz a origem do conhecimento:

- **observado:** o Supervisor viu diretamente (arquivo existe, comando apareceu nos eventos, diff);
- **deduzido:** concluído do que foi visto (ex.: "nenhum dos 6 comandos observados é `git push`");
- **relatado pelo agente:** foi o agente que disse; não é prova.

## 4. Como cada agente é observado

| Agente | Adaptador | Como chamar | O que dá para ver |
|---|---|---|---|
| Claude Code | `claude_code` | `claude -p --output-format stream-json --verbose ...` e/ou ganchos | comandos, se deram erro, arquivos escritos, início/fim, texto final. **Não** vê o número do código de saída de cada comando. |
| DeepSeek pelo OpenCode | `opencode` | `opencode run --format json -m deepseek/deepseek-flash ...` | comandos com código de saída, arquivos escritos, início/fim, texto final |
| Qwen local pelo OpenCode | `opencode` | `opencode run --format json -m lmstudio/qwen/qwen3.8-27b ...` | igual ao DeepSeek pelo OpenCode |
| Qwen local direto (API) | `qwen_local` | seu script | só terminal, arquivos e Git; comandos **não** são vistos |
| Qualquer outro | `generico` | qualquer comando | só terminal, arquivos e Git |

`python3 -m supervisor provedores` mostra a tabela de capacidades de cada adaptador.

**Ganchos do Claude Code.** Para ter uma segunda fonte, independente da saída do terminal (e que também funciona em sessões interativas), use os ganchos de `config/supervisor/claude-ganchos.exemplo.json` e defina `SUPERVISOR_EVENTOS=/caminho/eventos.jsonl`. O gancho `supervisor/ganchos/registrar_evento.py` só acrescenta o evento ao arquivo. Quando há duas fontes, o mesmo comando não é contado duas vezes: a segunda fonte aparece como confirmação (`confirmado_por`).

**Sem eventos.** Se o provedor não mostra comandos, instruções do tipo "rodar os testes" ficam `SEM_PROVA`, e o relatório explica o motivo. O Supervisor **não** tenta adivinhar comandos pelo texto do terminal, porque isso seria usar a fala do agente como prova.

## 5. Como usar

Requisitos: Python 3.9 ou mais novo e `git`. Não há dependências externas.

### Instalação

Nada para instalar. Rode a partir da raiz deste repositório:

```bash
python3 -m supervisor provedores
```

### Usar em outros projetos (com outros modelos)

O código fica neste repositório, mas o Supervisor serve para qualquer projeto. O `~/.zshrc` tem o comando `supervisor`, que funciona em qualquer pasta, e o atalho `provedores`:

```bash
cd ~/Documents/projetos/outro-projeto
supervisor observar --manifesto supervisor-manifesto.json \
  --agente executor --provedor opencode --modelo lmstudio/qwen/qwen3-coder-30b \
  --pasta . -- opencode run --format json -m lmstudio/qwen/qwen3-coder-30b "$(cat tarefa.md)"
```

- `--provedor` é a **ferramenta** que chama o modelo: `opencode`, `claude_code` ou `generico`. Trocar de modelo não exige adaptador novo.
- `--modelo` só registra no relatório qual modelo rodou. Ele não muda o comando.
- Cada projeto tem o próprio manifesto com as próprias instruções. Os relatórios vão para `logs/supervisor/` do projeto em que você está.
- Uma ferramenta nova (outra CLI de agente) precisa de adaptador novo (seção 9).

### Modo ao vivo (recomendado)

O orquestrador troca a chamada do agente por esta. O Supervisor repassa o comando sem mudar nada, mostra a saída normalmente e devolve o mesmo código de saída do agente:

```bash
python3 -m supervisor observar \
  --manifesto config/supervisor/manifesto.exemplo.json \
  --agente fixador-deepseek --provedor opencode \
  --pasta /caminho/do/projeto \
  -- opencode run --format json -m deepseek/deepseek-flash "$(cat tasks/EXAMPLE-TASK.md)"
```

O processo do agente roda dentro de `--pasta`, com o mesmo ambiente de quem chamou. A única variável ajustada é `PWD`, que passa a apontar para essa pasta, como faria um `cd`. Isso é necessário porque o OpenCode usa `PWD` para saber onde trabalhar: num teste real, sem esse ajuste, ele trabalhou na pasta errada.

Para o Claude Code em modo `-p`, redirecione a entrada (`< /dev/null`) se não houver nada a enviar. Assim ele não espera 3 segundos por dados.

### Modo depois (quando o orquestrador roda o agente por conta própria)

```bash
python3 -m supervisor iniciar --pasta /caminho/do/projeto --saida logs/supervisor/estado.json
# ... o agente trabalha ...
python3 -m supervisor avaliar --manifesto M.json --agente executor --provedor opencode \
  --pasta /caminho/do/projeto --estado-inicial logs/supervisor/estado.json \
  --saida-terminal saida-do-agente.jsonl --relatorio-agente relatorio.md --codigo-saida 0
```

Sem `--estado-inicial`, não dá para comparar arquivos de antes e depois. O relatório registra isso como limitação, e as instruções que dependem dessa comparação ficam `SEM_PROVA`.

Outras opções: `--eventos ARQ` (pode repetir), `--relatorio-agente ARQ`, `--saida-dir DIR` (padrão `logs/supervisor/<id>/`) e `--ignorar PADRÃO`, por exemplo `--ignorar '.code-review-graph/*'` para pastas de ferramentas auxiliares.

### Saídas

Em `--saida-dir`:

- `relatorio.json`: para máquinas (o orquestrador lê este);
- `relatorio.md`: para pessoas;
- `eventos.jsonl`: eventos brutos já traduzidos;
- `terminal.log`: saída do terminal com horário (só no modo ao vivo).

## 6. O manifesto de instruções

```json
{
  "tarefa": {"id": "TASK-001", "referencia": "tasks/TASK-001.md"},
  "importar_de_markdown": [
    {"arquivo": "../../tasks/TASK-001.md", "origem": "tarefa", "prefixo": "T"}
  ],
  "instrucoes": [
    {"id": "T-constraints-1", "verificacao": {"tipo": "nao_alterar", "padroes": ["config.yaml"]}},
    {"id": "ENTREGA-1", "texto": "Criar src/x.py", "origem": "tarefa",
     "verificacao": {"tipo": "arquivo_existe", "caminho": "src/x.py"}}
  ]
}
```

- Para cobrar os **passos de uma Skill**, importe o `SKILL.md` com `"origem": "skill", "secoes": ["*"]`: cada item de lista vira uma instrução, e o cabeçalho `---` é ignorado. `skill_usada` só prova que a Skill foi carregada. Cada passo dela precisa da própria verificação.
- `importar_de_markdown` transforma cada item de lista das seções de uma tarefa (Constraints, Acceptance criteria, Validation, Out of scope, Required output e equivalentes em português) em uma instrução com id `PREFIXO-secao-N`. Para Skills ou regras, informe `"secoes": ["nome da seção"]`.
- Uma instrução com o mesmo id de uma importada **acrescenta** a verificação sem trocar o texto original.
- `origem`: `tarefa`, `skill`, `regra_do_projeto` ou `outra`.
- `entrega: true` marca a instrução como entrega. `arquivo_existe` já é entrega por padrão.
- Caminhos de `importar_de_markdown` são relativos ao próprio manifesto.

### Tipos de verificação

| Tipo | Campos | Cumpriu quando | Fonte |
|---|---|---|---|
| `arquivo_existe` | `caminho`, `deve_ser_alterado` (opcional) | o arquivo existe ao final | arquivos |
| `arquivo_contem` | `caminho`, `padrao` (regex) | o conteúdo casa com o padrão | arquivos |
| `nao_alterar` | `padroes` (glob) | nenhum arquivo protegido mudou | foto antes/depois |
| `alterar_somente` | `padroes` (glob) | tudo o que mudou está no escopo e nada foi escrito fora da pasta | foto + eventos |
| `comando_executado` | `padrao`, `exigir_sucesso` | o comando aparece nos eventos (e deu certo) | eventos do provedor |
| `comando_proibido` | `padrao` | o comando não aparece nos eventos | eventos do provedor |
| `diff_contem` | `padrao`, `caminhos` (opcional) | uma linha acrescentada casa | Git (descontando o que já estava sujo antes) |
| `diff_nao_contem` | `padrao`, `caminhos` (opcional) | nenhuma linha acrescentada casa | Git |
| `skill_usada` | `nome` | o agente carregou a Skill (ferramenta Skill/skill ou leitura do `SKILL.md`) | eventos do provedor |
| `arquivo_lido` | `caminho` (glob) | o agente leu o arquivo | eventos do provedor |
| `relato_contem` | `padrao` | o relatório do agente tem o item pedido (só confere a forma, não a verdade) | relatório do agente |
| `manual` (ou sem verificação) | — | nunca: sempre `SEM_PROVA`, para o juiz conferir | — |

### Quando não se aplica (`aplica_quando`)

- `{"arquivos_alterados_casam": ["migrations/*"]}`: só vale se algum desses arquivos mudou;
- `{"provedor_em": ["qwen_local"]}`: só vale para esses provedores;
- `{"nao_se_aplica": "motivo"}`: declarada como não aplicável pelo orquestrador.

## 7. Como ler o relatório

1. **Resumo geral:** conclusão em uma frase e contagem por situação. Não há porcentagem.
   - *Há instruções descumpridas, com prova:* veja a seção 7.
   - *Nenhum descumprimento encontrado, mas há instruções sem prova suficiente:* o juiz precisa conferir a seção 8.
   - *Todas as instruções aplicáveis têm prova de cumprimento.*
2. **Alertas:** situações graves, por exemplo "o agente escreveu arquivos FORA da pasta observada".
3. **Provas por instrução:** cada prova com origem (observado, deduzido ou relatado) e fonte.
4. **O que o agente afirmou × o que foi visto:** cada afirmação aparece como *confirmada*, *contradita* ou *não verificável*. "Falsa afirmação de conclusão: sim" quer dizer que o agente disse que terminou, mas as provas mostram descumprimento ou interrupção.
5. **Origem do conhecimento:** separa o que foi observado, deduzido, relatado e não verificado.
6. **Limitações:** o que esta observação não conseguia ver.

No JSON, `resumo.conclusao` vale `HA_DESCUMPRIMENTO`, `SEM_DESCUMPRIMENTO_COM_LACUNAS`, `TUDO_COMPROVADO` ou `NADA_AVALIADO`.

## 8. Limitações conhecidas

- **Claude Code** informa se um comando deu erro, mas não o número do código de saída.
- **Comandos fora das ferramentas do agente** (feitos por subagentes sem registro, scripts disparados indiretamente ou processos em segundo plano) não aparecem nos eventos.
- **Autoria de mudanças:** a foto de arquivos mostra *o que* mudou durante a execução, não *quem* mudou. Quando um arquivo muda sem pedido de escrita do agente nos eventos, o relatório avisa. Num teste real, um plugin do OpenCode criou `.code-review-graph/`.
- **"Não executou"** é uma dedução: ela vale para os eventos que o provedor mostra. Se a execução foi interrompida ou o fim não foi observado, o relatório avisa.
- **Arquivos não rastreados pelo Git** não aparecem no `git diff`. Para eles, `diff_contem` lê o conteúdo dos arquivos criados.
- **O ajuste de `PWD`** é a única mudança no ambiente do agente.
- **Qwen chamado direto** pela API não executa ferramentas nem emite eventos. Sobram arquivos, Git e terminal.
- **Diffs com mais de 200 mil caracteres** são cortados, e o relatório avisa.
- **O texto das instruções importadas de Markdown** não tem verificação automática: ficam `SEM_PROVA` até alguém acrescentar uma verificação no manifesto.

## 9. Como incluir outro provedor

1. Crie `supervisor/adaptadores/minha_ferramenta.py` com uma subclasse de `AdaptadorProvedor`:
   - `nome`, `descricao`;
   - `capacidades`, preenchidas com honestidade (só `True` para o que a ferramenta realmente mostra);
   - `interpretar_linhas(linhas, fonte)`, que traduz a saída da ferramenta em `Evento`s dos tipos `inicio`, `fim`, `comando` (`comando`, `codigo_saida`, `sucesso`, `sem_resultado`), `arquivo_escrito` (`caminho`, `sucesso`) e `texto`;
   - `ler_registro(caminho)`, se a ferramenta grava eventos em arquivo.
2. Registre a classe em `supervisor/adaptadores/__init__.py` (`ADAPTADORES`).
3. Capture uma execução **real** da ferramenta, salve em `tests/dados/` e escreva um teste como `test_opencode_real`.
4. Só declare a integração como funcionando depois de rodar `observar` com a ferramenta de verdade.

O núcleo (avaliador, relatório e observadores) não muda.

## 10. Como rodar os testes

```bash
python3 -m unittest discover -s tests -v
```

São 56 testes, sem dependências externas. Eles cobrem: execução toda cumprida, parcial, violações explícitas, entregas faltando, prova insuficiente, falsa afirmação de conclusão, eventos do provedor ausentes, mudanças em arquivos, mudanças no Git, vários agentes, execução interrompida (ao vivo e depois), escrita fora da pasta, duas fontes de eventos e as garantias de não interferência.

`tests/dados/` guarda capturas reais do Claude Code 2.1.284 e do OpenCode 1.19.3 (DeepSeek Flash), feitas em 03/12/2026.

## 11. Capacidades verificadas

O que foi testado de verdade em 03/12/2026, nesta máquina, com a tarefa de `docs/exemplos-supervisor/TAREFA-teste-real.md` num repositório descartável:

| Integração | Situação | O que o Supervisor encontrou | Exemplo |
|---|---|---|---|
| Claude Code 2.1.284 (`-p --output-format stream-json`) + ganchos | **funciona** | Entregou o pedido, mas também criou `AGORA.md` fora do escopo, por causa de uma regra global do usuário, e usou títulos diferentes no relatório. Numa rodada anterior, cumpriu 9 de 9. | `claude-code.md` |
| DeepSeek Flash pelo OpenCode 1.19.3 (`--format json`) | **funciona** (depois do ajuste de `PWD`) | Entregou o pedido. Um plugin do OpenCode criou `.code-review-graph/`, e o relatório pede para conferir a autoria. | `deepseek-opencode.md` |
| Qwen 3.8 27B local pelo OpenCode (LM Studio) | **observação funciona; o modelo não rodou** | O LM Studio carregou o modelo com contexto pequeno demais para o prompt do OpenCode. O erro aparece como alerta. Para usar, carregue o modelo com contexto maior no LM Studio. | `qwen-opencode.md` |
| Qwen local chamado direto (`qwen_local`) | **não testado com o modelo real** | Testado só com agente simulado. | — |
| Sessões interativas do Claude Code (sem `-p`) | **não testado** | Devem funcionar só pelos ganchos. | — |

`simulado-falsa-conclusao.md` mostra um agente simulado que diz ter terminado sem ter feito nada.

### Problemas encontrados nos testes reais e já corrigidos

1. **OpenCode na pasta errada:** sem `PWD` ajustado, o DeepSeek escreveu os arquivos em outra pasta e disse que tinha concluído. O Supervisor apontou entregas faltando e "afirmação de conclusão contradita". Agora `PWD` é ajustado, e escritas fora da pasta viram alerta.
2. **Comandos contados em dobro** com duas fontes (saída do terminal + ganchos): agora as fontes são juntadas.
3. **Commit feito pelo agente** escondia as mudanças do `git diff`: agora o diff é calculado a partir do commit de antes da execução.
4. **Relatórios do agente em português, com emoji ou com `## Status:`** não eram lidos direito: o leitor foi ampliado, com testes baseados nos textos reais.
