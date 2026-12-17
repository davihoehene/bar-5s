"""
Modelos de validação de entrada (Schemas Pydantic) da API.

Estes modelos garantem que os dados enviados pelo frontend ou via
`/docs` (Swagger UI) tenham os tipos corretos antes de chegarem ao SQLite.
"""

from typing import Optional
from pydantic import BaseModel, Field


class AjusteEstoqueInput(BaseModel):
    """Payload para incremento ou decremento rápido de estoque durante o turno."""

    delta: float = Field(
        ...,
        description="Variação de quantidade. Use negativo para saída (ex.: -0.5) e positivo para entrada (ex.: 2).",
    )
    tipo: str = Field(
        default="AJUSTE",
        description="Categoria da movimentação (ex.: AJUSTE_TURNO, DESPERDICIO).",
    )
    observacao: Optional[str] = Field(
        default=None,
        description="Anotação opcional para auditoria no histórico.",
    )


class DefinirQuantidadeInput(BaseModel):
    """Payload para sobrescrever a quantidade exata (ou marcar como pendente/NULL)."""

    quantidade: Optional[float] = Field(
        default=None,
        description="Novo saldo do item. Enviar None/null marca o item como PARCIAL_PENDENTE.",
    )
    estoque_minimo: Optional[float] = Field(
        default=None,
        description="Permite atualizar o estoque mínimo opcionalmente junto da contagem.",
    )
    observacao: Optional[str] = None


class CriarItemEstoqueInput(BaseModel):
    """Payload para cadastro de um novo item no estoque."""

    area_planilha: str
    setor: str
    produto: str
    quantidade: Optional[float] = None
    unidade: str
    estoque_minimo: float = 0


class ToggleTarefaInput(BaseModel):
    """Payload para concluir ou reabrir uma tarefa do checklist 5S."""

    feito: bool
    quem_fez: Optional[str] = "FELPS"


class RegistrarVendaInput(BaseModel):
    """Payload para registrar uma venda de teste ou importada."""

    drink_id: Optional[int] = None
    produto_nome: str
    quantidade: int = Field(default=1, ge=1)
    valor_total: float = Field(default=0.0, ge=0)
    origem: str = "TESTE_TURNO"