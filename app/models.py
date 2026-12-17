"""
Modelos de validação de entrada (Schemas Pydantic) da API.

Garante tipagem e validação de dados antes de persistir no SQLite.
"""

from typing import Optional
from pydantic import BaseModel, Field


class AjusteEstoqueInput(BaseModel):
    """Payload para ajuste relativo (-0.5, +0.5, +1, etc.) no estoque."""

    delta: float = Field(
        ...,
        description="Variação de quantidade. Negativo para saída, positivo para entrada.",
    )
    tipo: str = Field(default="AJUSTE_TURNO")
    observacao: Optional[str] = None


class DefinirQuantidadeInput(BaseModel):
    """Payload para alterar saldo exato (ou NULL para pendente/parcial) e/ou estoque mínimo."""

    quantidade: Optional[float] = Field(
        default=None,
        description="Novo saldo do item. None/null marca como pendente/parcial.",
    )
    estoque_minimo: Optional[float] = Field(
        default=None,
        description="Novo estoque mínimo definido pelo bar.",
    )
    observacao: Optional[str] = None


class CriarItemEstoqueInput(BaseModel):
    """Payload para inserir um novo produto/cachaça/insumo no estoque."""

    area_planilha: str = Field(..., description="Ex.: BAR, SOFT, INSUMOS, OPERACAO")
    setor: str = Field(..., description="Ex.: CACHAÇA, DESTILADOS, SOFT, INSUMO, HORTI")
    produto: str = Field(..., min_length=1)
    quantidade: Optional[float] = Field(default=None, description="Pode ser None para pendente/parcial")
    unidade: str = Field(..., min_length=1, description="Ex.: GARRAFA, 1L, 700ml, FD 12, KG, UN")
    estoque_minimo: float = Field(default=0.0, ge=0)


class CriarTarefaInput(BaseModel):
    """Payload para criar uma nova tarefa 5S com recorrência opcional em dias."""

    setor: str = Field(default="DRINKS")
    tarefa: str = Field(..., min_length=1)
    quando: Optional[str] = None
    prazo: Optional[str] = Field(default=None, description="Ex.: 17/12 ou 17/12/2026")
    frequencia_dias: Optional[int] = Field(
        default=None,
        ge=1,
        description="A cada quantos dias a tarefa deve repetir (ex.: 3, 15). None = tarefa única.",
    )
    quem_fez: Optional[str] = None
    divide_com: Optional[str] = None
    emergencia: str = Field(default="NORMAL")


class AtualizarTarefaInput(BaseModel):
    """Payload para concluir/reabrir tarefa ou editar frequência/prazo."""

    feito: Optional[bool] = None
    quem_fez: Optional[str] = "FELPS"
    frequencia_dias: Optional[int] = Field(default=None, ge=0)
    prazo: Optional[str] = None
    quando: Optional[str] = None


class RegistrarVendaInput(BaseModel):
    """Payload para registrar venda de teste com baixa automática em ingredientes vinculados."""

    drink_id: Optional[int] = None
    produto_nome: str
    quantidade: int = Field(default=1, ge=1)
    valor_total: float = Field(default=0.0, ge=0)
    origem: str = "TESTE_TURNO"