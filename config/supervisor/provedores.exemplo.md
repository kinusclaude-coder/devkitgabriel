# Como chamar cada agente sob o Supervisor

Todos os exemplos rodam da raiz deste repositório. Troque `PASTA` pela pasta do projeto onde o agente trabalha.

## Claude Code (eventos ao vivo pela saída stream-json)

    python3 -m supervisor observar --manifesto config/supervisor/manifesto.exemplo.json \
      --agente executor-claude --provedor claude_code --pasta PASTA -- \
      claude -p --output-format stream-json --verbose "$(cat tasks/EXAMPLE-TASK.md)"

## DeepSeek pelo OpenCode

    python3 -m supervisor observar --manifesto config/supervisor/manifesto.exemplo.json \
      --agente fixador-deepseek --provedor opencode --pasta PASTA -- \
      opencode run --format json -m deepseek/deepseek-flash "$(cat tasks/EXAMPLE-TASK.md)"

## Qwen local pelo OpenCode (LM Studio)

    python3 -m supervisor observar --manifesto config/supervisor/manifesto.exemplo.json \
      --agente executor-qwen --provedor opencode --pasta PASTA -- \
      opencode run --format json -m lmstudio/qwen/qwen3.8-27b "$(cat tasks/EXAMPLE-TASK.md)"

## Qwen local chamado direto (sem ferramentas, sem eventos)

    python3 -m supervisor observar ... --provedor qwen_local -- <seu script que chama o Qwen>

## Execução que o Supervisor não acompanhou ao vivo

    python3 -m supervisor iniciar --pasta PASTA --saida logs/supervisor/estado.json
    # ... o orquestrador roda o agente do jeito dele ...
    python3 -m supervisor avaliar --manifesto M --agente A --provedor opencode --pasta PASTA \
      --estado-inicial logs/supervisor/estado.json --saida-terminal saida-do-agente.jsonl \
      --relatorio-agente relatorio-do-agente.md --codigo-saida 0
