"""A pretend bank with its own books. UPI IDs ending @fail or @timeout act out those problems."""
import db
from payments.base import Gateway, Result
from utils import clock


class MockGateway(Gateway):
    name = "mock"

    async def send(self, key: str, upi: str, amount: float) -> Result:
        if upi.endswith("@fail"):
            return Result("failed", detail="UPI ID not found")
        reference = "MOCK-" + key.replace("-", "")[:20].upper()
        await db.write("INSERT INTO mock_transfers VALUES (:k, :r, :u, :a, :n) ON DUPLICATE KEY UPDATE mock_transfers.amount = mock_transfers.amount",
                       k=key, r=reference, u=upi, a=amount, n=clock.utcnow())
        if upi.endswith("@timeout"):
            return Result("unknown", detail="The bank didn't answer in time")
        return Result("paid", reference)

    async def lookup(self, key: str) -> Result:
        row = await db.one("SELECT reference FROM mock_transfers WHERE idempotency_key = :k", k=key)
        return Result("paid", row["reference"]) if row else Result("not_found")
