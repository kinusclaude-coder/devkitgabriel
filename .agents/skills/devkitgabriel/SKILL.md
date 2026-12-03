---
name: devkitgabriel
description: "Começar o dia: mostra o modo da sessão (usarSkGlobal ou usarSkprojIA) e o próximo passo do AGORA.md (modo TDAH)."
allowed-tools: Bash(bash scripts/qual-modo.sh), Bash(bash scripts/agora.sh)
---
Verificação feita pelo sistema, não pelo modelo:

!`bash scripts/qual-modo.sh`

AGORA.md deste projeto (modo TDAH):

!`bash scripts/agora.sh`

Responda ao usuário, em português, só com:
1. a linha MODO acima, exatamente como está;
2. o "Próximo passo" e o "Onde parei" do AGORA.md, em uma ou duas linhas cada.

Pedido que veio junto com o comando (pode estar vazio): $ARGUMENTS

Se houver pedido, continue com ele normalmente depois disso. Mostrar o modo não encerra o trabalho.

Se você não é o Claude Code e os comandos acima aparecem como texto, rode você mesmo `bash scripts/qual-modo.sh` e `bash scripts/agora.sh` e use a saída.
