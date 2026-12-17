"""
Módulo de acesso ao banco de dados SQLite.

Responsável por:
- Definir o caminho do arquivo de banco (`bar_5s.db`).
- Fornecer conexões configuradas com `sqlite3.Row` e chaves estrangeiras ativas.
- Criar as tabelas iniciais e aplicar migrações leves de colunas quando necessário.
"""

import sqlite3
from pathlib import Path

# Caminho absoluto para o arquivo SQLite na raiz do projeto
DB_PATH = Path(__file__).resolve().parent.parent / "bar_5s.db"


def get_connection() -> sqlite3.Connection:
    """
    Abre e retorna uma conexão com o banco SQLite.

    - `check_same_thread=False`: permite uso seguro nas requisições do FastAPI.
    - `row_factory=sqlite3.Row`: permite acessar colunas pelo nome.
    - `PRAGMA foreign_keys = ON`: garante integridade referencial no SQLite.
    """
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _garantir_colunas_tarefas(cur: sqlite3.Cursor) -> None:
    """
    Garante que a tabela `tarefas_5s` possua `frequencia_dias` e `proximo_prazo`
    mesmo em bancos `bar_5s.db` criados em versões anteriores.
    """
    colunas = {row["name"] for row in cur.execute("PRAGMA table_info(tarefas_5s)").fetchall()}
    if "frequencia_dias" not in colunas:
        cur.execute("ALTER TABLE tarefas_5s ADD COLUMN frequencia_dias INTEGER;")
    if "proximo_prazo" not in colunas:
        cur.execute("ALTER TABLE tarefas_5s ADD COLUMN proximo_prazo TEXT;")


def init_db() -> None:
    """
    Cria todas as tabelas necessárias caso ainda não existam e executa
    migrações incrementais seguras.
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript("""
    -- Itens de estoque consolidados das abas BAR, SOFT, INSUMOS e OPERAÇÃO
    CREATE TABLE IF NOT EXISTS itens_estoque (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        area_planilha TEXT NOT NULL,            -- Origem macro: BAR, SOFT, INSUMOS, OPERACAO
        setor TEXT NOT NULL,                    -- Subdivisão: DESTILADOS, XAROPES, CACHAÇA, SOFT, HORTI, etc.
        produto TEXT NOT NULL,                  -- Nome comercial do produto/insumo/equipamento
        quantidade REAL,                        -- NULL = pendente/parcial; 0 = zerado em estoque
        unidade TEXT NOT NULL,                  -- Ex.: 1L, 750ml, GARRAFA, FD 12, KG, UN
        estoque_minimo REAL NOT NULL DEFAULT 0, -- Limite mínimo definido pelo bar para alerta de reposição
        custo_unitario REAL,                    -- Reservado para cálculo de CMV/margem
        atualizado_em TEXT NOT NULL             -- Última alteração do item
    );

    -- Histórico de entradas, saídas, contagens e ajustes manuais de estoque
    CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_id INTEGER NOT NULL REFERENCES itens_estoque(id) ON DELETE CASCADE,
        tipo TEXT NOT NULL,                     -- AJUSTE_TURNO, CONTAGEM_PARCIAL_OU_MANUAL, SAIDA_VENDA, DESPERDICIO
        delta REAL NOT NULL,                    -- Variação aplicada (- saída / + entrada)
        quantidade_antes REAL,                  -- Saldo anterior (NULL se estava pendente)
        quantidade_depois REAL,                 -- Saldo resultante
        observacao TEXT,                        -- Contexto livre para auditoria
        criado_em TEXT NOT NULL
    );

    -- Checklist operacional 5S com recorrência configurável e semáforo de prazos
    CREATE TABLE IF NOT EXISTS tarefas_5s (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        codigo_planilha INTEGER,                -- Código de referência da planilha original
        setor TEXT NOT NULL,                    -- Ex.: DRINKS, MANUTENÇÃO
        tarefa TEXT NOT NULL,                   -- Descrição curta da tarefa
        quando TEXT NOT NULL,                   -- Descrição da frequência (ex.: A CADA 3 DIAS, A CADA 15 DIAS, SEMANAL)
        feito INTEGER NOT NULL DEFAULT 0,       -- 0 = pendente no ciclo atual, 1 = concluída no ciclo atual
        ultima_vez TEXT,                        -- Data resumida da última conclusão (DD/MM)
        quem_fez TEXT,                          -- Responsável pela última execução
        divide_com TEXT,                        -- Equipe que divide a atividade
        prazo TEXT,                             -- Prazo atual em DD/MM (ou YYYY-MM-DD / DD/MM/YYYY)
        status_prazo TEXT,                      -- Campo legado/descritivo opcional
        emergencia TEXT NOT NULL DEFAULT 'NORMAL', -- CRITICA, ALTA, NORMAL
        frequencia_dias INTEGER,                -- Intervalo em dias para repetir (ex.: 3, 7, 15); NULL = única
        proximo_prazo TEXT,                     -- Próxima data limite calculada após concluir (DD/MM/YYYY)
        atualizado_em TEXT NOT NULL
    );

    -- Cabeçalho das fichas técnicas de drinks
    CREATE TABLE IF NOT EXISTS drinks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL UNIQUE,
        categoria TEXT NOT NULL,                -- AUTORAIS, CLÁSSICOS, KITS, SEM ÁLCOOL
        copo TEXT,
        equipamentos TEXT,
        processo TEXT,
        finalizacao TEXT,
        obs TEXT,
        preco_venda REAL
    );

    -- Ingredientes vinculados a cada drink
    CREATE TABLE IF NOT EXISTS drink_ingredientes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        drink_id INTEGER NOT NULL REFERENCES drinks(id) ON DELETE CASCADE,
        ingrediente_nome TEXT NOT NULL,
        quantidade_texto TEXT NOT NULL,
        quantidade_num REAL,
        unidade_num TEXT,
        item_estoque_id INTEGER REFERENCES itens_estoque(id) ON DELETE SET NULL
    );

    -- Registro de vendas (teste manual ou futura importação)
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

    _garantir_colunas_tarefas(cur)
    conn.commit()
    conn.close()