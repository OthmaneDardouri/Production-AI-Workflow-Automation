class BudgetExceededError(Exception):
    """Raised when an LLM call would exceed the configured spend limits.

    Never retried: retrying a blocked call only burns more money.
    """

    def __init__(self, message: str, scope: str, spent_eur: float, limit_eur: float):
        super().__init__(message)
        self.scope = scope
        self.spent_eur = spent_eur
        self.limit_eur = limit_eur
