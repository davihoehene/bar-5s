"""
API FastAPI e servidor do frontend estático do projeto Bar 5S.

Inclui:
- Inicialização do banco SQLite e seed inicial baseado nas planilhas.
- Cadastro e atualização de estoque com estoque mínimo e ajustes de 0.5 / +1.
- Checklist 5S com frequência configurável em dias, reagendamento ao concluir
  e cálculo do semáforo (Verde = concluída, Vermelho = atrasada, Amarelo = no prazo/alerta).
- Fichas técnicas e registro de vendas com baixa automática em insumos vinculados.
"""

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import get_connection, init_db
from app.models import (
    AjusteEstoqueInput,
    AtualizarTarefaInput,
    CriarItemEstoqueInput,
    CriarTarefaInput,
    DefinirQuantidadeInput,
    RegistrarVendaInput,
)

# Instância principal da aplicação FastAPI
app = FastAPI(
    title="Bar 5S - Operação & Estoque",
    description="Aplicação para gestão 5S, estoque por setor, recorrência de tarefas e fichas técnicas.",
    version="0.2.0",
)

# Diretório de arquivos estáticos (HTML/CSS/JS) dentro de `app/static`
STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def now_iso() -> str:
    """Retorna data e hora atuais formatadas como `YYYY-MM-DD HH:MM:SS`."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _parse_prazo_data(prazo_str: Optional[str], ref_date: date) -> Optional[date]:
    """
    Converte strings de prazo (`DD/MM`, `DD/MM/YYYY` ou `YYYY-MM-DD`) em `date`.
    Quando o prazo vem sem ano (ex.: `15/12` ou `17/12`), assume o ano da data
    de referência (`ref_date`).
    """
    if not prazo_str:
        return None
    texto = prazo_str.strip()
    if not texto:
        return None

    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, fmt).date()
        except ValueError:
            continue

    try:
        dt_curto = datetime.strptime(texto, "%d/%m")
        return date(ref_date.year, dt_curto.month, dt_curto.day)
    except ValueError:
        return None


def _calcular_semaforo_tarefa(tarefa: dict, hoje: date) -> dict:
    """
    Calcula o status do semáforo para uma tarefa 5S:
    - `VERDE` (`CONCLUIDA`): tarefa marcada como concluída (`feito == 1`).
    - `VERMELHO` (`ATRASADA`): não concluída e a data limite já passou (`prazo_dt < hoje`).
    - `AMARELO` (`PENDENTE_NO_PRAZO`): não concluída e ainda dentro do prazo (ou sem data limite).
    """
    feito = bool(tarefa.get("feito"))
    prazo_efetivo = tarefa.get("proximo_prazo") or tarefa.get("prazo")
    prazo_dt = _parse_prazo_data(prazo_efetivo, hoje)

    dias_atraso = 0
    dias_restantes = None

    if prazo_dt is not None:
        diff = (prazo_dt - hoje).days
        dias_restantes = diff
        if diff < 0:
            dias_atraso = abs(diff)

    if feito:
        cor = "VERDE"
        rotulo_semaforo = "CONCLUÍDA"
    elif prazo_dt is not None and prazo_dt < hoje:
        cor = "VERMELHO"
        rotulo_semaforo = f"ATRASADA ({dias_atraso}d)"
    else:
        cor = "AMARELO"
        if dias_restantes == 0:
            rotulo_semaforo = "VENCE HOJE"
        elif dias_restantes is not None and dias_restantes > 0:
            rotulo_semaforo = f"NO PRAZO ({dias_restantes}d)"
        else:
            rotulo_semaforo = "PENDENTE"

    tarefa["prazo_efetivo"] = prazo_efetivo
    tarefa["semaforo_cor"] = cor
    tarefa["semaforo_rotulo"] = rotulo_semaforo
    tarefa["dias_atraso"] = dias_atraso
    tarefa["dias_restantes"] = dias_restantes
    return tarefa


def seed_initial_data() -> None:
    """
    Popula o banco com uma amostra inicial das planilhas caso esteja vazio.
    """
    conn = get_connection()
    cur = conn.cursor()

    if cur.execute("SELECT COUNT(*) FROM itens_estoque").fetchone()[0] == 0:
        ts = now_iso()
        itens_seed = [
            ("BAR", "DESTILADOS", "Orloff Vodka", 9.5, "1L", 4.0, ts),
            ("BAR", "DESTILADOS", "Smirnoff Vodka", 3.0, "998ml", 2.0, ts),
            ("BAR", "DESTILADOS", "Fernet Branca", 1.3, "1L", 1.5, ts),
            ("BAR", "DESTILADOS", "Gin Helena", 2.0, "5L", 1.0, ts),
            ("BAR", "DESTILADOS", "Campari", 5.5, "1L", 3.0, ts),
            ("BAR", "DESTILADOS", "Martini Rosso", 4.0, "1L", 2.0, ts),
            ("BAR", "DESTILADOS", "Aperol", 4.5, "1L", 2.0, ts),
            ("BAR", "DESTILADOS", "Cynar", 1.0, "900ml", 1.0, ts),
            ("BAR", "DESTILADOS", "Jagermeister", 0.7, "700ml", 1.0, ts),
            ("BAR", "DESTILADOS", "Johnnie Walker Blondie", 2.3, "750ml", 1.5, ts),
            ("BAR", "DESTILADOS", "Angostura", 1.3, "200ml", 1.0, ts),
            ("BAR", "DESTILADOS", "Jim Beam Bourbon", 2.3, "1L", 1.5, ts),
            ("BAR", "DESTILADOS", "Licor 43", None, "750ml", 1.0, ts),
            ("BAR", "XAROPES", "Xarope Monin Lichia", 7.5, "700ml", 3.0, ts),
            ("BAR", "XAROPES", "Xarope Monin Toranja", 0.0, "700ml", 2.0, ts),
            ("BAR", "XAROPES", "Xarope Monin Gengibre", 1.0, "700ml", 2.0, ts),
            ("BAR", "CACHAÇA", "Power Jam", 0.0, "GARRAFA", 1.0, ts),
            ("BAR", "CACHAÇA", "Meu Garoto Jambu", 1.0, "GARRAFA", 1.0, ts),
            ("BAR", "CACHAÇA", "Paratiense Milho Verde", 0.3, "GARRAFA", 1.0, ts),
            ("BAR", "CACHAÇA", "Alpes dos Propps Jambu com Mel", 1.5, "GALÃO", 1.0, ts),
            ("SOFT", "SOFT", "Água com gás", 7.0, "FD 12", 4.0, ts),
            ("SOFT", "SOFT", "Água sem gás", 4.0, "FD 12", 3.0, ts),
            ("SOFT", "SOFT", "Coca-Cola Original Lata", 5.0, "FD 12", 4.0, ts),
            ("SOFT", "SOFT", "Schweppes Tônica", 0.0, "FD 6", 3.0, ts),
            ("SOFT", "SOFT", "Red Bull Tropical", 14.0, "UNIDADE", 12.0, ts),
            ("SOFT", "SOFT", "Red Bull Pomelo", 0.0, "UNIDADE", 12.0, ts),
            ("INSUMOS", "INSUMO", "Maguary Manga", 26.0, "GARRAFA", 10.0, ts),
            ("INSUMOS", "INSUMO", "Maguary Maracujá", 20.0, "GARRAFA", 10.0, ts),
            ("INSUMOS", "INSUMO", "Leite Condensado", 0.0, "PACOTE 5KG", 1.0, ts),
            ("INSUMOS", "INSUMO", "Açúcar", 4.0, "KG", 2.0, ts),
            ("INSUMOS", "HORTI", "Limão", 0.0, "KG", 5.0, ts),
            ("INSUMOS", "HORTI", "Laranja Umbigo", 2.0, "KG", 3.0, ts),
            ("INSUMOS", "HORTI", "Gengibre", 0.0, "KG", 1.0, ts),
            ("OPERACAO", "OPERAÇÃO", "Abridor de Cerveja", None, "CX", 1.0, ts),
            ("OPERACAO", "DRINKS", "Dosador", None, "UN", 4.0, ts),
        ]
        cur.executemany(
            """
            INSERT INTO itens_estoque
            (area_planilha, setor, produto, quantidade, unidade, estoque_minimo, atualizado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            itens_seed,
        )

    if cur.execute("SELECT COUNT(*) FROM tarefas_5s").fetchone()[0] == 0:
        ts = now_iso()
        tarefas_seed = [
            (75, "DRINKS", "ESTOQUE BAR", "A CADA 3 DIAS", 0, "13/12", "FELPS", "FELPS, BUCK, ZÃO", "17/12", "VENCE HOJE", "CRITICA", 3, None, ts),
            (76, "DRINKS", "ESTOQUE SOFT", "A CADA 3 DIAS", 0, "13/12", "FELPS", "FELPS, BUCK, ZÃO", "17/12", "VENCE HOJE", "CRITICA", 3, None, ts),
            (77, "DRINKS", "LIMPEZA DOS COOLERS", "A CADA 7 DIAS", 0, None, None, None, "19/12", "VENCE EM BREVE", "NORMAL", 7, None, ts),
            (78, "DRINKS", "LIMPEZA DE SETOR", "A CADA 7 DIAS", 0, None, None, None, "19/12", "VENCE EM BREVE", "NORMAL", 7, None, ts),
            (79, "DRINKS", "ORGANIZAÇÃO DE SETOR", "A CADA 7 DIAS", 0, None, None, None, "19/12", "VENCE EM BREVE", "NORMAL", 7, None, ts),
            (101, "MANUTENÇÃO", "ESTOQUE INSUMOS", "A CADA 15 DIAS", 0, "13/12", "FELPS", "FELPS, BUCK, ZÃO", "15/12", "ATRASADA", "CRITICA", 15, None, ts),
            (119, "DRINKS", "CRIAR PADRÃO DE PRODUÇÃO", "ÚNICA", 0, None, None, "FELPS", None, "SEM PRAZO", "ALTA", None, None, ts),
            (120, "DRINKS", "FINALIZAR XAROPE DE POMELO", "ÚNICA", 0, None, None, "FELPS", None, "SEM PRAZO", "ALTA", None, None, ts),
        ]
        cur.executemany(
            """
            INSERT INTO tarefas_5s
            (codigo_planilha, setor, tarefa, quando, feito, ultima_vez, quem_fez, divide_com, prazo, status_prazo, emergencia, frequencia_dias, proximo_prazo, atualizado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            tarefas_seed,
        )

    if cur.execute("SELECT COUNT(*) FROM drinks").fetchone()[0] == 0:
        drinks_seed = [
            (
                "RABO DE TEXUGO",
                "AUTORAIS",
                "300ml comum",
                "mixing glass, dosador, bailarina, strainer",
                "Colocar gelo no mixing glass e adicionar todos destilados; mexer por X segundos, coar com strainer em copo com gelo.",
                "x",
                "LICOR BUTIÁ ? na ficha original",
            ),
            (
                "MACONDO",
                "AUTORAIS",
                "450ml",
                "dosador, bailarina",
                "Coloque as doses no copo cheio de gelo e mexa bem até ficar homogêneo.",
                "x",
                None,
            ),
            (
                "CLONAZEPAM",
                "AUTORAIS",
                "300ml copo baixo",
                "coqueteleira, maçarico, dosador, strainer, peneira, prato de metal",
                "Caramelizar meia-lua de laranja com açúcar no prato de metal; bater líquidos na coqueteleira; coagem dupla; decorar com laranja brûlée.",
                "laranja brûlée",
                None,
            ),
            (
                "GIN TÔNICA",
                "CLÁSSICOS",
                "450ml",
                "dosador, bailarina",
                "Coloque as doses no copo cheio de gelo e mexa.",
                "limão em rodela",
                None,
            ),
        ]
        cur.executemany(
            """
            INSERT INTO drinks (nome, categoria, copo, equipamentos, processo, finalizacao, obs)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            drinks_seed,
        )

        rabo_id = cur.execute("SELECT id FROM drinks WHERE nome = 'RABO DE TEXUGO'").fetchone()[0]
        macondo_id = cur.execute("SELECT id FROM drinks WHERE nome = 'MACONDO'").fetchone()[0]
        gt_id = cur.execute("SELECT id FROM drinks WHERE nome = 'GIN TÔNICA'").fetchone()[0]
        gin_id = cur.execute("SELECT id FROM itens_estoque WHERE produto = 'Gin Helena'").fetchone()[0]
        xarope_lichia_id = cur.execute("SELECT id FROM itens_estoque WHERE produto = 'Xarope Monin Lichia'").fetchone()[0]
        xarope_toranja_id = cur.execute("SELECT id FROM itens_estoque WHERE produto = 'Xarope Monin Toranja'").fetchone()[0]

        ingredientes_seed = [
            (rabo_id, "VERMUTE ROSSO", "30ml", 30.0, "ml", None),
            (rabo_id, "CYNAR", "30ml", 30.0, "ml", None),
            (rabo_id, "LICOR BUTIÁ", "?", None, None, None),
            (rabo_id, "LIMÃO ESPREMIDO", "1 un", 1.0, "un", None),
            (macondo_id, "GIN HELENA", "50ml", 50.0, "ml", gin_id),
            (macondo_id, "SUCO DE LIMÃO", "100ml", 100.0, "ml", None),
            (macondo_id, "XAROPE LICHIA", "30ml", 30.0, "ml", xarope_lichia_id),
            (macondo_id, "XAROPE TORANJA", "20ml", 20.0, "ml", xarope_toranja_id),
            (macondo_id, "ANGOSTURA", "2 dashes", None, None, None),
            (macondo_id, "LARANJA", "30g", 30.0, "g", None),
            (gt_id, "GIN HELENA", "50ml", 50.0, "ml", gin_id),
            (gt_id, "ÁGUA TÔNICA", "170ml", 170.0, "ml", None),
            (gt_id, "LIMÃO EM RODELA", "30g", 30.0, "g", None),
        ]
        cur.executemany(
            """
            INSERT INTO drink_ingredientes
            (drink_id, ingrediente_nome, quantidade_texto, quantidade_num, unidade_num, item_estoque_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ingredientes_seed,
        )

    conn.commit()
    conn.close()


@app.on_event("startup")
def on_startup() -> None:
    """Inicializa banco, aplica migrações e carrega dados iniciais."""
    init_db()
    seed_initial_data()


@app.get("/")
def serve_frontend():
    """Serve a interface HTML principal em `/`."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/estoque")
def listar_estoque(
    area: Optional[str] = Query(default=None),
    setor: Optional[str] = Query(default=None),
    apenas_alertas: bool = Query(default=False),
):
    """Lista itens de estoque com status calculado (`ZERADO`, `ABAIXO_MINIMO`, `PARCIAL_PENDENTE`, `OK`)."""
    conn = get_connection()
    query = "SELECT * FROM itens_estoque WHERE 1=1"
    params = []

    if area and area != "TODAS":
        query += " AND area_planilha = ?"
        params.append(area)
    if setor and setor != "TODOS":
        query += " AND setor = ?"
        params.append(setor)

    query += " ORDER BY area_planilha, setor, produto"
    rows = [dict(r) for r in conn.execute(query, params).fetchall()]
    conn.close()

    resultado = []
    for item in rows:
        qtd = item["quantidade"]
        minimo = item["estoque_minimo"] or 0

        if qtd is None:
            status = "PARCIAL_PENDENTE"
        elif qtd <= 0:
            status = "ZERADO"
        elif qtd <= minimo:
            status = "ABAIXO_MINIMO"
        else:
            status = "OK"

        item["status_estoque"] = status
        if apenas_alertas and status == "OK":
            continue
        resultado.append(item)

    return resultado


@app.post("/api/estoque")
def criar_item_estoque(payload: CriarItemEstoqueInput):
    """Insere um novo item no estoque já com `estoque_minimo` definido pelo bar."""
    conn = get_connection()
    ts = now_iso()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO itens_estoque
        (area_planilha, setor, produto, quantidade, unidade, estoque_minimo, atualizado_em)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.area_planilha.strip().upper(),
            payload.setor.strip().upper(),
            payload.produto.strip(),
            payload.quantidade,
            payload.unidade.strip(),
            round(max(0.0, payload.estoque_minimo), 3),
            ts,
        ),
    )
    novo_id = cur.lastrowid
    conn.commit()
    item = dict(conn.execute("SELECT * FROM itens_estoque WHERE id = ?", (novo_id,)).fetchone())
    conn.close()
    return item


@app.post("/api/estoque/{item_id}/ajustar")
def ajustar_estoque(item_id: int, payload: AjusteEstoqueInput):
    """Aplica ajuste escalonado (-0.5, +0.5, +1, etc.) e grava histórico de movimentação."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM itens_estoque WHERE id = ?", (item_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Item não encontrado")

    antes = row["quantidade"]
    base = 0.0 if antes is None else float(antes)
    depois = round(max(0.0, base + payload.delta), 3)
    ts = now_iso()

    conn.execute(
        "UPDATE itens_estoque SET quantidade = ?, atualizado_em = ? WHERE id = ?",
        (depois, ts, item_id),
    )
    conn.execute(
        """
        INSERT INTO movimentacoes_estoque
        (item_id, tipo, delta, quantidade_antes, quantidade_depois, observacao, criado_em)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (item_id, payload.tipo, payload.delta, antes, depois, payload.observacao, ts),
    )
    conn.commit()
    atualizado = dict(conn.execute("SELECT * FROM itens_estoque WHERE id = ?", (item_id,)).fetchone())
    conn.close()
    return atualizado


@app.put("/api/estoque/{item_id}/quantidade")
def definir_quantidade(item_id: int, payload: DefinirQuantidadeInput):
    """Atualiza quantidade exata (ou `None` para parcial/pendente) e/ou `estoque_minimo`."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM itens_estoque WHERE id = ?", (item_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Item não encontrado")

    antes = row["quantidade"]
    depois = None if payload.quantidade is None else round(max(0.0, payload.quantidade), 3)
    novo_minimo = row["estoque_minimo"] if payload.estoque_minimo is None else round(max(0.0, payload.estoque_minimo), 3)
    ts = now_iso()

    conn.execute(
        """
        UPDATE itens_estoque
        SET quantidade = ?, estoque_minimo = ?, atualizado_em = ?
        WHERE id = ?
        """,
        (depois, novo_minimo, ts, item_id),
    )
    delta = 0.0 if (antes is None or depois is None) else round(depois - antes, 3)
    conn.execute(
        """
        INSERT INTO movimentacoes_estoque
        (item_id, tipo, delta, quantidade_antes, quantidade_depois, observacao, criado_em)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (item_id, "CONTAGEM_PARCIAL_OU_MANUAL", delta, antes, depois, payload.observacao, ts),
    )
    conn.commit()
    atualizado = dict(conn.execute("SELECT * FROM itens_estoque WHERE id = ?", (item_id,)).fetchone())
    conn.close()
    return atualizado


@app.get("/api/tarefas")
def listar_tarefas():
    """Retorna as tarefas 5S com cálculo de semáforo (`VERDE`, `AMARELO`, `VERMELHO`)."""
    conn = get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM tarefas_5s ORDER BY feito ASC, id ASC").fetchall()]
    conn.close()

    hoje = datetime.now().date()
    return [_calcular_semaforo_tarefa(t, hoje) for t in rows]


@app.post("/api/tarefas")
def criar_tarefa(payload: CriarTarefaInput):
    """Cria uma nova tarefa 5S com recorrência opcional em dias."""
    conn = get_connection()
    ts = now_iso()
    freq = payload.frequencia_dias if (payload.frequencia_dias and payload.frequencia_dias > 0) else None
    quando_texto = payload.quando.strip() if payload.quando else (f"A CADA {freq} DIAS" if freq else "ÚNICA")

    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO tarefas_5s
        (codigo_planilha, setor, tarefa, quando, feito, ultima_vez, quem_fez, divide_com, prazo, status_prazo, emergencia, frequencia_dias, proximo_prazo, atualizado_em)
        VALUES (NULL, ?, ?, ?, 0, NULL, ?, ?, ?, NULL, ?, ?, NULL, ?)
        """,
        (
            payload.setor.strip().upper(),
            payload.tarefa.strip(),
            quando_texto,
            payload.quem_fez,
            payload.divide_com,
            payload.prazo.strip() if payload.prazo else None,
            payload.emergencia.strip().upper(),
            freq,
            ts,
        ),
    )
    novo_id = cur.lastrowid
    conn.commit()
    row = dict(conn.execute("SELECT * FROM tarefas_5s WHERE id = ?", (novo_id,)).fetchone())
    conn.close()
    return _calcular_semaforo_tarefa(row, datetime.now().date())


@app.patch("/api/tarefas/{tarefa_id}")
def atualizar_tarefa(tarefa_id: int, payload: AtualizarTarefaInput):
    """
    Atualiza a tarefa 5S:
    - Quando `feito=True` e há `frequencia_dias > 0`: calcula o próximo prazo
      somando `frequencia_dias` à data atual, atualiza `ultima_vez` e mantém
      o ciclo recorrente visível para o próximo período.
    - Permite também alterar `frequencia_dias` e `prazo` manualmente.
    """
    conn = get_connection()
    row = conn.execute("SELECT * FROM tarefas_5s WHERE id = ?", (tarefa_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")

    hoje_dt = datetime.now().date()
    ts = now_iso()

    freq_atual = row["frequencia_dias"]
    if payload.frequencia_dias is not None:
        freq_atual = payload.frequencia_dias if payload.frequencia_dias > 0 else None

    prazo_atual = payload.prazo if payload.prazo is not None else row["prazo"]
    proximo_prazo = row["proximo_prazo"]
    ultima_vez = row["ultima_vez"]
    feito_int = row["feito"]

    quando_atual = payload.quando if payload.quando is not None else row["quando"]
    if payload.frequencia_dias is not None and payload.quando is None:
        quando_atual = f"A CADA {freq_atual} DIAS" if freq_atual else "ÚNICA"

    if payload.feito is not None:
        if payload.feito:
            feito_int = 1
            ultima_vez = hoje_dt.strftime("%d/%m")
            if freq_atual:
                prox_dt = hoje_dt + timedelta(days=freq_atual)
                proximo_prazo = prox_dt.strftime("%d/%m/%Y")
                prazo_atual = prox_dt.strftime("%d/%m")
        else:
            feito_int = 0

    conn.execute(
        """
        UPDATE tarefas_5s
        SET feito = ?, ultima_vez = ?, quem_fez = ?, prazo = ?, quando = ?,
            frequencia_dias = ?, proximo_prazo = ?, atualizado_em = ?
        WHERE id = ?
        """,
        (
            feito_int,
            ultima_vez,
            payload.quem_fez or row["quem_fez"],
            prazo_atual,
            quando_atual,
            freq_atual,
            proximo_prazo,
            ts,
            tarefa_id,
        ),
    )
    conn.commit()
    atualizada = dict(conn.execute("SELECT * FROM tarefas_5s WHERE id = ?", (tarefa_id,)).fetchone())
    conn.close()
    return _calcular_semaforo_tarefa(atualizada, hoje_dt)


@app.get("/api/drinks")
def listar_drinks():
    """Retorna fichas técnicas e ingredientes com saldos vinculados."""
    conn = get_connection()
    drinks = [dict(d) for d in conn.execute("SELECT * FROM drinks ORDER BY categoria, nome").fetchall()]
    for d in drinks:
        ings = [
            dict(i)
            for i in conn.execute(
                """
                SELECT di.*, ie.produto AS estoque_produto, ie.quantidade AS estoque_qtd, ie.unidade AS estoque_unidade
                FROM drink_ingredientes di
                LEFT JOIN itens_estoque ie ON di.item_estoque_id = ie.id
                WHERE di.drink_id = ?
                """,
                (d["id"],),
            ).fetchall()
        ]
        d["ingredientes"] = ings
    conn.close()
    return drinks


@app.post("/api/vendas")
def registrar_venda(payload: RegistrarVendaInput):
    """Registra venda e executa baixa automática em ingredientes vinculados."""
    conn = get_connection()
    ts = now_iso()
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO vendas_registro (drink_id, produto_nome, quantidade, valor_total, origem, criado_em)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (payload.drink_id, payload.produto_nome, payload.quantidade, payload.valor_total, payload.origem, ts),
    )
    venda_id = cur.lastrowid

    baixas = []
    if payload.drink_id:
        ings = conn.execute(
            """
            SELECT di.*, ie.id AS est_id, ie.produto, ie.quantidade AS est_qtd, ie.unidade AS est_un
            FROM drink_ingredientes di
            JOIN itens_estoque ie ON di.item_estoque_id = ie.id
            WHERE di.drink_id = ? AND di.quantidade_num IS NOT NULL
            """,
            (payload.drink_id,),
        ).fetchall()

        for ing in ings:
            consumo_base = ing["quantidade_num"] * payload.quantidade
            un_estoque = (ing["est_un"] or "").upper()
            un_ing = (ing["unidade_num"] or "").lower()

            delta_estoque = None
            if un_estoque == "5L" and un_ing == "ml":
                delta_estoque = -round(consumo_base / 5000.0, 4)
            elif un_estoque == "1L" and un_ing == "ml":
                delta_estoque = -round(consumo_base / 1000.0, 4)
            elif un_estoque == "700ML" and un_ing == "ml":
                delta_estoque = -round(consumo_base / 700.0, 4)

            if delta_estoque is not None and ing["est_qtd"] is not None:
                novo_qtd = round(max(0.0, float(ing["est_qtd"]) + delta_estoque), 4)
                conn.execute(
                    "UPDATE itens_estoque SET quantidade = ?, atualizado_em = ? WHERE id = ?",
                    (novo_qtd, ts, ing["est_id"]),
                )
                conn.execute(
                    """
                    INSERT INTO movimentacoes_estoque
                    (item_id, tipo, delta, quantidade_antes, quantidade_depois, observacao, criado_em)
                    VALUES (?, 'SAIDA_VENDA', ?, ?, ?, ?, ?)
                    """,
                    (
                        ing["est_id"],
                        delta_estoque,
                        ing["est_qtd"],
                        novo_qtd,
                        f"Venda #{venda_id}: {payload.quantidade}x {payload.produto_nome}",
                        ts,
                    ),
                )
                baixas.append({"produto": ing["produto"], "delta": delta_estoque, "novo_saldo": novo_qtd})

    conn.commit()
    conn.close()
    return {"venda_id": venda_id, "baixas_estoque": baixas}


@app.get("/api/dashboard")
def resumo_dashboard():
    """Retorna métricas de estoque, semáforo de tarefas 5S, vendas e últimas movimentações."""
    conn = get_connection()
    itens = [dict(r) for r in conn.execute("SELECT * FROM itens_estoque").fetchall()]
    zerados = sum(1 for i in itens if i["quantidade"] is not None and i["quantidade"] <= 0)
    abaixo_min = sum(
        1
        for i in itens
        if i["quantidade"] is not None and 0 < i["quantidade"] <= (i["estoque_minimo"] or 0)
    )
    parciais = sum(1 for i in itens if i["quantidade"] is None)

    hoje = datetime.now().date()
    tarefas_calc = [_calcular_semaforo_tarefa(dict(t), hoje) for t in conn.execute("SELECT * FROM tarefas_5s").fetchall()]
    vermelhas = sum(1 for t in tarefas_calc if t["semaforo_cor"] == "VERMELHO")
    amarelas = sum(1 for t in tarefas_calc if t["semaforo_cor"] == "AMARELO")
    verdes = sum(1 for t in tarefas_calc if t["semaforo_cor"] == "VERDE")

    vendas_row = conn.execute(
        "SELECT COALESCE(SUM(quantidade), 0) AS itens_vendidos, COALESCE(SUM(valor_total), 0) AS faturamento FROM vendas_registro"
    ).fetchone()

    ultimas_movs = [
        dict(m)
        for m in conn.execute(
            """
            SELECT me.*, ie.produto, ie.unidade
            FROM movimentacoes_estoque me
            JOIN itens_estoque ie ON me.item_id = ie.id
            ORDER BY me.id DESC LIMIT 15
            """
        ).fetchall()
    ]
    conn.close()

    return {
        "estoque": {
            "total_itens": len(itens),
            "zerados": zerados,
            "abaixo_minimo": abaixo_min,
            "parciais_pendentes": parciais,
        },
        "tarefas_5s": {
            "vermelho_atrasadas": vermelhas,
            "amarelo_pendentes": amarelas,
            "verde_concluidas": verdes,
        },
        "vendas_teste": {
            "itens_vendidos": vendas_row["itens_vendidos"],
            "faturamento": round(float(vendas_row["faturamento"]), 2),
        },
        "ultimas_movimentacoes": ultimas_movs,
    }