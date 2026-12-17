# Bar 5S — Gestão Operacional, Estoque e Padronização

Protótipo funcional desenvolvido em **Python + FastAPI + SQLite** inspirado na filosofia **5S** (*Seiri, Seiton, Seiso, Seiketsu, Shitsuke*), criado para validar em turno real a padronização de fichas técnicas, controle de estoque por setor, checklist operacional e registro de vendas de um bar.

## Funcionalidades da V1 (Protótipo de Turno)

- **Controle de Estoque por Área/Setor:** filtros por `BAR`, `SOFT`, `INSUMOS` e `OPERACAO`, diferenciação entre item zerado (`0`) e pendente/parcial (`NULL`), ajuste rápido (`-0.5`, `+1`) e contagem exata.
- **Checklist 5S:** acompanhamento de tarefas por setor, periodicidade e prazo, com marcação rápida de conclusão.
- **Fichas Técnicas & Simulação de Vendas:** visualização de ingredientes, equipamentos e preparo; registro de venda com baixa automática em estoque para ingredientes vinculados (conversão `ml` para `700ml`, `1L` e `5L`).
- **Painel & Log de Auditoria:** resumo de alertas (zerados, abaixo do mínimo, parciais) e histórico das últimas movimentações persistidas no SQLite.

## Estrutura do Projeto

```text
bar-5s/
├── app/
│   ├── __init__.py       # Inicialização do pacote e versão
│   ├── main.py           # Rotas FastAPI, seed inicial e servidor estático
│   ├── database.py       # Conexão SQLite e criação das tabelas
│   ├── models.py         # Schemas Pydantic de validação
│   └── static/
│       └── index.html    # Interface mobile-first para uso no turno
├── requirements.txt      # Dependências Python
├── bar_5s.db             # Banco SQLite gerado automaticamente ao iniciar
└── README.md             # Documentação do projeto