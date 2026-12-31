"""RazorpayX payouts in test mode. Off unless PAYMENT_GATEWAY=razorpay."""
import httpx

from config.settings import get_settings
from payments.base import Gateway, Result

API = "https://api.razorpay.com/v1"
_STATES = {"processed": "paid", "failed": "failed", "rejected": "failed", "cancelled": "failed", "reversed": "failed"}


class RazorpayGateway(Gateway):
    name = "razorpay"

    def __init__(self):
        self.s = get_settings()
        if not self.s.RAZORPAY_KEY_ID.startswith("rzp_test_"):
            raise RuntimeError("Only Razorpay test keys are allowed")

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=API, auth=(self.s.RAZORPAY_KEY_ID, self.s.RAZORPAY_KEY_SECRET), timeout=10)

    @staticmethod
    def _read(body: dict) -> Result:
        return Result(_STATES.get(body.get("status"), "unknown"), body.get("id"), str(body.get("status")))

    async def send(self, key, upi, amount):
        body = {"account_number": self.s.RAZORPAY_ACCOUNT_NUMBER, "amount": round(amount * 100), "currency": "INR", "mode": "UPI",
                "purpose": "payout", "queue_if_low_balance": True, "reference_id": key[:40],
                "fund_account": {"account_type": "vpa", "vpa": {"address": upi},
                                 "contact": {"name": "GigKavach worker", "type": "customer"}}}
        try:
            async with self._client() as http:
                r = await http.post("/payouts", json=body, headers={"X-Payout-Idempotency": key})
        except httpx.HTTPError as e:
            return Result("unknown", detail=type(e).__name__)
        if r.status_code >= 500 or r.status_code in (408, 409, 429):
            return Result("unknown", detail=f"HTTP {r.status_code}")
        if r.status_code >= 400:
            return Result("failed", detail=str(r.json().get("error", {}).get("description", r.status_code))[:200])
        return self._read(r.json())

    async def lookup(self, key):
        try:
            async with self._client() as http:
                r = await http.get("/payouts", params={"account_number": self.s.RAZORPAY_ACCOUNT_NUMBER, "reference_id": key[:40]})
                r.raise_for_status()
        except httpx.HTTPError as e:
            return Result("unknown", detail=type(e).__name__)
        items = r.json().get("items", [])
        return self._read(items[0]) if items else Result("not_found")
