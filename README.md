# Bar 5S — Gestão Operacional, Estoque e Padronização

Protótipo funcional desenvolvido em **Python + FastAPI + SQLite** inspirado na filosofia **5S** (*Seiri, Seiton, Seiso, Seiketsu, Shitsuke*), criado para validar em turno real a padronização de fichas técnicas, controle de estoque por setor, checklist recorrente com semáforo e registro de vendas de um bar.

## Funcionalidades da V2 (Protótipo de Turno)

- **Controle de Estoque por Área/Setor:** filtros por `BAR`, `SOFT`, `INSUMOS` e `OPERACAO`, diferenciação entre item zerado (`0`) e pendente/parcial (`NULL`), ajustes rápidos (`-0.5`, `+0.5`, `+1`), edição de saldo e definição de `estoque_minimo` pelo bar.
- **Inserção de Novos Produtos e Tarefas:** formulário para adicionar novas cachaças, insumos ou itens com `estoque_minimo` e cadastrar tarefas 5S com recorrência configurável em dias.
- **Checklist 5S Recorrente & Semáforo:**
  - **Verde:** tarefa concluída.
  - **Amarelo:** pendente dentro do prazo.
  - **Vermelho:** prazo vencido (em atraso).
  - Ao concluir uma tarefa com frequência em dias definida (ex.: `3` ou `15` dias), o sistema registra a conclusão e calcula o próximo prazo automaticamente.
- **Fichas Técnicas & Simulação de Vendas:** visualização de ingredientes e baixa automática em insumos vinculados.
- **Painel & Log de Auditoria:** resumo de alertas e histórico das últimas movimentações persistidas no SQLite.

## Estrutura do Projeto

```text
bar-5s/
├── app/
│   ├── __init__.py       # Inicialização do pacote e versão
│   ├── main.py           # Rotas FastAPI, seed inicial, semáforo e servidor estático
│   ├── database.py       # Conexão SQLite, criação de tabelas e migrações leves
│   ├── models.py         # Schemas Pydantic de validação
│   └── static/
│       └── index.html    # Interface mobile-first para uso no turno
├── requirements.txt      # Dependências Python
├── bar_5s.db             # Banco SQLite gerado automaticamente ao iniciar
└── README.md             # Documentação do projeto