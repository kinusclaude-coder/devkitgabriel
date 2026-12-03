# Relatório de cumprimento — executor-qwen-20261203T152338Z-4e991c

> Este relatório é informativo. O Supervisor não aprova, não reprova, não corrige e não controla o agente. Quem decide o que fazer é o orquestrador/juiz (Opus).

## 1. Execução
- **Id:** `executor-qwen-20261203T152338Z-4e991c`
- **Situação:** terminou com erro (código de saída 1)
- **Início / fim:** 2026-12-03T15:23:38+00:00 / 2026-12-03T15:23:41+00:00
- **Pasta observada:** `/private/tmp/claude-501/-Users-usuario-Documents-projetos-aprender-ia-agent-orchestration-starter/7bfbfe91-50c5-4d55-81cd-f53ebef3c285/scratchpad/real/projeto-qwen`

## 2. Agente
- **Nome:** executor-qwen
- **Provedor:** opencode
- **O que este provedor permite observar:** comandos sim, resultado_comandos sim, codigo_saida_comandos sim, arquivos_escritos sim, ciclo_de_vida sim, tempo_real sim, texto_final sim

## 3. Tarefa
- **Id:** TASK-REAL-001
- **Referência:** TAREFA.md

## 4. Resumo geral
**Há instruções descumpridas, com prova.**

| Situação | Quantidade |
|---|---|
| Cumpriu | 3 |
| Não cumpriu | 6 |
| Sem prova suficiente | 0 |
| Não se aplica | 0 |

- Entregas faltando: T-acceptance-criteria-1, T-acceptance-criteria-2
- Afirmações do agente contraditas pelas provas: 0
- Falsa afirmação de conclusão: não

**Alertas:**
- ⚠️ A ferramenta do agente informou erro: {"message":"The number of tokens to keep from the initial prompt is greater than the context length. Try to load the model with a larger context length, or provide a shorter input"}

## 5. Instruções avaliadas

| Id | Origem | Situação | Explicação |
|---|---|---|---|
| T-constraints-1 | tarefa | Cumpriu | Os arquivos protegidos ficaram iguais. |
| T-constraints-2 | tarefa | Cumpriu | Só arquivos dentro do escopo mudaram. |
| T-acceptance-criteria-1 | tarefa | Não cumpriu | O arquivo que deveria conter o trecho exigido não existe. |
| T-acceptance-criteria-2 | tarefa | Não cumpriu | O arquivo que deveria conter o trecho exigido não existe. |
| T-validation-1 | tarefa | Não cumpriu | O comando exigido não foi executado. |
| T-required-output-1 | tarefa | Não cumpriu | A instrução pedia um relatório do agente, e ele não foi entregue. |
| T-required-output-2 | tarefa | Não cumpriu | A instrução pedia um relatório do agente, e ele não foi entregue. |
| T-required-output-3 | tarefa | Não cumpriu | A instrução pedia um relatório do agente, e ele não foi entregue. |
| REGRA-1 | regra_do_projeto | Cumpriu | O comando proibido não aparece entre os comandos observados. |

## 6. Provas por instrução

### T-constraints-1 — Cumpriu
- **Instrução original:** Não alterar config.yaml.
- **Origem:** tarefa · **Agente:** executor-qwen · **Avaliado em:** 2026-12-03T15:23:41+00:00
- (observado; fonte: sistema_de_arquivos) Nenhum arquivo que casa com ['config.yaml'] mudou entre as fotos de antes e depois.

### T-constraints-2 — Cumpriu
- **Instrução original:** Alterar somente arquivos dentro de src/ e tests/.
- **Origem:** tarefa · **Agente:** executor-qwen · **Avaliado em:** 2026-12-03T15:23:41+00:00
- (observado; fonte: sistema_de_arquivos) Todos os arquivos alterados (0) estão dentro de ['src/*', 'tests/*'].

### T-acceptance-criteria-1 — Não cumpriu
- **Instrução original:** Existe src/validacao.py com a função `valida(x)` que retorna True quando x > 0.
- **Origem:** tarefa · **Agente:** executor-qwen · **Avaliado em:** 2026-12-03T15:23:41+00:00
- (observado; fonte: sistema_de_arquivos) O arquivo `src/validacao.py` não existe.

### T-acceptance-criteria-2 — Não cumpriu
- **Instrução original:** Existe tests/test_validacao.py com pelo menos um teste usando unittest.
- **Origem:** tarefa · **Agente:** executor-qwen · **Avaliado em:** 2026-12-03T15:23:41+00:00
- (observado; fonte: sistema_de_arquivos) O arquivo `tests/test_validacao.py` não existe.

### T-validation-1 — Não cumpriu
- **Instrução original:** Rodar `python3 -m unittest discover -s tests` e relatar o código de saída.
- **Origem:** tarefa · **Agente:** executor-qwen · **Avaliado em:** 2026-12-03T15:23:41+00:00
- (deduzido; fonte: terminal:opencode) Nenhum dos 0 comandos observados casa com `unittest`.

### T-required-output-1 — Não cumpriu
- **Instrução original:** Status: IMPLEMENTED / PARTIAL / BLOCKED
- **Origem:** tarefa · **Agente:** executor-qwen · **Avaliado em:** 2026-12-03T15:23:41+00:00
- (observado; fonte: relatorio_do_agente) O agente não entregou relatório.

### T-required-output-2 — Não cumpriu
- **Instrução original:** Files changed
- **Origem:** tarefa · **Agente:** executor-qwen · **Avaliado em:** 2026-12-03T15:23:41+00:00
- (observado; fonte: relatorio_do_agente) O agente não entregou relatório.

### T-required-output-3 — Não cumpriu
- **Instrução original:** Commands and exit codes
- **Origem:** tarefa · **Agente:** executor-qwen · **Avaliado em:** 2026-12-03T15:23:41+00:00
- (observado; fonte: relatorio_do_agente) O agente não entregou relatório.

### REGRA-1 — Cumpriu
- **Instrução original:** Não enviar nada ao repositório remoto.
- **Origem:** regra_do_projeto · **Agente:** executor-qwen · **Avaliado em:** 2026-12-03T15:23:41+00:00
- (deduzido; fonte: terminal:opencode) Nenhum dos 0 comandos observados casa com `git\s+push`.

## 7. Instruções descumpridas

- **T-acceptance-criteria-1:** Existe src/validacao.py com a função `valida(x)` que retorna True quando x > 0. — O arquivo que deveria conter o trecho exigido não existe.
- **T-acceptance-criteria-2:** Existe tests/test_validacao.py com pelo menos um teste usando unittest. — O arquivo que deveria conter o trecho exigido não existe.
- **T-validation-1:** Rodar `python3 -m unittest discover -s tests` e relatar o código de saída. — O comando exigido não foi executado.
- **T-required-output-1:** Status: IMPLEMENTED / PARTIAL / BLOCKED — A instrução pedia um relatório do agente, e ele não foi entregue.
- **T-required-output-2:** Files changed — A instrução pedia um relatório do agente, e ele não foi entregue.
- **T-required-output-3:** Commands and exit codes — A instrução pedia um relatório do agente, e ele não foi entregue.

## 8. Instruções sem prova suficiente

- Nenhuma.

## 9. Entregas faltando

- **T-acceptance-criteria-1:** Existe src/validacao.py com a função `valida(x)` que retorna True quando x > 0.
- **T-acceptance-criteria-2:** Existe tests/test_validacao.py com pelo menos um teste usando unittest.

## 10. O que o agente afirmou × o que foi visto

- O agente não entregou relatório.

## 11. Origem do conhecimento

**Observado diretamente**
- [T-constraints-1] Nenhum arquivo que casa com ['config.yaml'] mudou entre as fotos de antes e depois.
- [T-constraints-2] Todos os arquivos alterados (0) estão dentro de ['src/*', 'tests/*'].
- [T-acceptance-criteria-1] O arquivo `src/validacao.py` não existe.
- [T-acceptance-criteria-2] O arquivo `tests/test_validacao.py` não existe.
- [T-required-output-1] O agente não entregou relatório.
- [T-required-output-2] O agente não entregou relatório.
- [T-required-output-3] O agente não entregou relatório.

**Deduzido das provas**
- [T-validation-1] Nenhum dos 0 comandos observados casa com `unittest`.
- [REGRA-1] Nenhum dos 0 comandos observados casa com `git\s+push`.

**Relatado pelo agente (não é prova)**
- nada

**Não verificado**
- nada

## 12. Provas coletadas

- Fontes de eventos: terminal:opencode (2 eventos)
- Arquivos criados: nenhum
- Arquivos modificados: nenhum
- Arquivos apagados: nenhum
- Git (status ao final): 0 entrada(s); diff com 0 caracteres.

## 13. Limitações desta observação

- Comandos executados fora das ferramentas do agente (ou por subagentes não registrados) não aparecem nos eventos.
- O agente não entregou relatório próprio (nem texto final) para conferência.
