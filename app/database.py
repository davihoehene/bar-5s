"""
Módulo de acesso ao banco de dados SQLite.

Responsável por:
- Definir o caminho do arquivo de banco (`bar_5s.db`).
- Fornecer conexões configuradas com `sqlite3.Row` e chaves estrangeiras ativas.
- Criar a estrutura inicial de tabelas (idempotente com `IF NOT EXISTS`).
"""

import sqlite3
from pathlib import Path

# Caminho absoluto para o arquivo SQLite na raiz do projeto
DB_PATH = Path(__file__).resolve().parent.parent / "bar_5s.db"


def get_connection() -> sqlite3.Connection:
    """
    Abre e retorna uma conexão com o banco SQLite.

    - `check_same_thread=False`: permite uso seguro em requisições do FastAPI.
    - `row_factory=sqlite3.Row`: permite acessar colunas pelo nome (como dicionário).
    - `PRAGMA foreign_keys = ON`: garante integridade referencial no SQLite.
    """
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    """
    Cria todas as tabelas necessárias caso ainda não existam.

    Convenções adotadas:
    - `quantidade` em `itens_estoque` aceita NULL para diferenciar item
      pendente de contagem (parcial) de item efetivamente zerado (0).
    - Datas são armazenadas em texto ISO (`YYYY-MM-DD HH:MM:SS`) para
      facilitar leitura e ordenação simples no SQLite.
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript("""
    -- Itens de estoque consolidados das abas BAR, SOFT, INSUMOS e OPERAÇÃO
    CREATE TABLE IF NOT EXISTS itens_estoque (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        area_planilha TEXT NOT NULL,          -- Origem macro: BAR, SOFT, INSUMOS, OPERACAO
        setor TEXT NOT NULL,                  -- Subdivisão: DESTILADOS, XAROPES, CACHAÇA, SOFT, HORTI, etc.
        produto TEXT NOT NULL,                -- Nome comercial do insumo/equipamento
        quantidade REAL,                      -- NULL = pendente/parcial; 0 = zerado em estoque
        unidade TEXT NOT NULL,                -- Ex.: 1L, 750ml, GARRAFA, FD 12, KG, UN
        estoque_minimo REAL NOT NULL DEFAULT 0, -- Gatilho para alerta de reposição
        custo_unitario REAL,                  -- Reservado para cálculo de CMV na evolução do projeto
        atualizado_em TEXT NOT NULL           -- Última modificação do registro
    );

    -- Histórico imutável de entradas, saídas, contagens e ajustes manuais
    CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_id INTEGER NOT NULL REFERENCES itens_estoque(id) ON DELETE CASCADE,
        tipo TEXT NOT NULL,                   -- AJUSTE_TURNO, CONTAGEM_PARCIAL_OU_MANUAL, SAIDA_VENDA, DESPERDICIO
        delta REAL NOT NULL,                  -- Variação aplicada (- saída / + entrada)
        quantidade_antes REAL,                -- Saldo anterior (NULL se estava pendente)
        quantidade_depois REAL,               -- Saldo resultante
        observacao TEXT,                      -- Contexto livre (ex.: origem da venda ou nota do turno)
        criado_em TEXT NOT NULL
    );

    -- Checklist operacional baseado na filosofia 5S (limpeza, organização e contagens)
    CREATE TABLE IF NOT EXISTS tarefas_5s (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        codigo_planilha INTEGER,              -- Código de referência vindo da planilha original
        setor TEXT NOT NULL,                  -- Ex.: DRINKS, MANUTENÇÃO
        tarefa TEXT NOT NULL,                 -- Descrição curta da atividade
        quando TEXT NOT NULL,                 -- Frequência: QUINTA E DOMINGO, SEMANAL, ÚNICA
        feito INTEGER NOT NULL DEFAULT 0,     -- Booleano SQLite: 0 = pendente, 1 = concluída
        ultima_vez TEXT,                      -- Data resumida da última execução (ex.: 17/12)
        quem_fez TEXT,                        -- Responsável que concluiu
        divide_com TEXT,                      -- Equipe que compartilha a tarefa
        prazo TEXT,                           -- Data limite resumida
        status_prazo TEXT,                    -- Ex.: VENCE HOJE, VENCE EM BREVE, SEM PRAZO
        emergencia TEXT NOT NULL DEFAULT 'NORMAL', -- CRITICA, ALTA, NORMAL
        atualizado_em TEXT NOT NULL
    );

    -- Cabeçalho das fichas técnicas de drinks (padronização de preparo)
    CREATE TABLE IF NOT EXISTS drinks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL UNIQUE,
        categoria TEXT NOT NULL,              -- AUTORAIS, CLÁSSICOS, KITS, SEM ÁLCOOL
        copo TEXT,                            -- Copo padrão de serviço
        equipamentos TEXT,                    -- Utensílios necessários
        processo TEXT,                        -- Passo a passo de preparo
        finalizacao TEXT,                     -- Guarnição/acabamento
        obs TEXT,                             -- Dúvidas ou pendências da ficha original
        preco_venda REAL                      -- Reservado para cálculo de margem/faturamento
    );

    -- Ingredientes vinculados a cada drink (permite baixa automática no estoque)
    CREATE TABLE IF NOT EXISTS drink_ingredientes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        drink_id INTEGER NOT NULL REFERENCES drinks(id) ON DELETE CASCADE,
        ingrediente_nome TEXT NOT NULL,       -- Nome conforme ficha técnica
        quantidade_texto TEXT NOT NULL,       -- Ex.: "50ml", "2 dashes", "?"
        quantidade_num REAL,                  -- Valor numérico padronizado para cálculo
        unidade_num TEXT,                     -- Unidade base: "ml", "g", "un"
        item_estoque_id INTEGER REFERENCES itens_estoque(id) ON DELETE SET NULL
    );

    -- Registro de vendas (teste manual no turno ou futura importação CSV/API)
    CREATE TABLE IF NOT EXISTS vendas_registro (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        drink_id INTEGER REFERENCES drinks(id) ON DELETE SET NULL,
        produto_nome TEXT NOT NULL,
        quantidade INTEGER NOT NULL DEFAULT 1,
        valor_total REAL NOT NULL DEFAULT 0,
        origem TEXT NOT NULL DEFAULT 'TESTE_TURNO',
        criado_em TEXT NOT NULL
    );
    """)

    conn.commit()
    conn.close()