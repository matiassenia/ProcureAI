"""Reserva conservadora por ejecución; los intentos fallidos también consumen reserva."""
from dataclasses import dataclass
from decimal import Decimal, localcontext

from app.application.errors import ProcessingError


@dataclass
class ExecutionBudget:
    max_calls: int
    max_tokens: int
    max_cost: Decimal | None = None
    calls: int = 0
    reserved_tokens: int = 0
    reserved_cost: Decimal = Decimal("0")
    last_cost: Decimal | None = None

    def restore(self, attempts):
        """Reconstruye reservas persistidas; consumo remoto desconocido nunca se libera."""
        for item in attempts:
            if item.get("simulated"):
                continue
            self.calls += 1
            # Intentos históricos sin reserva: bloquear nuevo consumo de forma conservadora.
            self.reserved_tokens += item.get("reserved_tokens", self.max_tokens)
            value = item.get("reserved_cost_usd")
            if value is not None:
                self.reserved_cost += Decimal(value)
            elif self.max_cost is not None:
                self.reserved_cost += self.max_cost

    def reserve(self, input_bound: int, output_bound: int, input_price=None, output_price=None):
        cost = None
        if input_price is not None and output_price is not None:
            with localcontext() as context:
                context.prec = 50
                cost = (Decimal(input_bound) * input_price + Decimal(output_bound) * output_price) / Decimal(1000000)
        if self.max_cost is not None and cost is None:
            raise ProcessingError("llm_budget_unpriced", "El límite monetario requiere ambas tarifas explícitas.")
        if (self.calls + 1 > self.max_calls or self.reserved_tokens + input_bound + output_bound > self.max_tokens
                or (self.max_cost is not None and self.reserved_cost + cost > self.max_cost)):
            raise ProcessingError("llm_budget_exceeded", "La ejecución alcanzó su límite de consumo de IA.")
        self.calls += 1
        self.last_cost = cost
        self.reserved_tokens += input_bound + output_bound
        self.reserved_cost += cost or Decimal(0)
