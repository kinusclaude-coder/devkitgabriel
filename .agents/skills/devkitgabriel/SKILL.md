---
name: devkitgabriel
description: "Começar o dia: mostra o modo da sessão, o modo de trabalho (kit ou direto) e o próximo passo do AGORA.md (modo TDAH). Com 'direto' ou 'kit', troca o modo de trabalho."
allowed-tools: Bash(bash scripts/trocar-modelo.sh --curto), Bash(bash scripts/qual-modo.sh), Bash(bash scripts/agora.sh), Bash(bash scripts/modo-trabalho.sh), Bash(bash scripts/modo-trabalho.sh direto), Bash(bash scripts/modo-trabalho.sh kit)
---
Verificação feita pelo sistema, não pelo modelo:

!`bash scripts/qual-modo.sh`

!`bash scripts/modo-trabalho.sh`

!`bash scripts/trocar-modelo.sh --curto`

AGORA.md deste projeto (modo TDAH):

!`bash scripts/agora.sh`

Pedido que veio junto com o comando (pode estar vazio): $ARGUMENTS

1. Se o pedido começar com a palavra `direto` ou `kit`, rode `bash scripts/modo-trabalho.sh <essa palavra>` e considere o novo modo. O resto do texto, se houver, é o pedido.
2. Responda ao usuário, em português, só com:
   - a linha MODO acima, exatamente como está;
   - o modo de trabalho atual, em uma linha; no modo `kit`, também quem faz cada papel (papel → modelo), em uma linha curta;
   - o "Próximo passo" e o "Onde parei" do AGORA.md, em uma ou duas linhas cada.
3. Se houver pedido, continue com ele normalmente, seguindo o `AGENTS.md` no modo de trabalho atual. Mostrar o modo não encerra o trabalho.

Se você não é o Claude Code e os comandos acima aparecem como texto, rode você mesmo `bash scripts/qual-modo.sh`, `bash scripts/modo-trabalho.sh`, `bash scripts/trocar-modelo.sh --curto` e `bash scripts/agora.sh` e use a saída.
