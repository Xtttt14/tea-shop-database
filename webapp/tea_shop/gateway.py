"""No real payments: deterministic, restart-safe simulation by reference number."""
class FakePaymentGateway:
    def result(self, reference, *, testing=False, outcome=None):
        # Failure scenarios are controlled by trusted test configuration, not HTTP input.
        if testing and outcome in {'FAILED', 'VERIFYING'}:
            return outcome
        return 'SUCCESS'
