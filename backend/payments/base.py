"""What every payment gateway must do. One answer means money: 'paid'."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Result:
    outcome: str  # paid | failed | unknown | not_found
    reference: str | None = None
    detail: str = ""


class Gateway:
    name = ""

    async def send(self, key: str, upi: str, amount: float) -> Result:
        """Pay once per key. 'unknown' means it may have been paid: look it up, never resend blindly."""
        raise NotImplementedError

    async def lookup(self, key: str) -> Result:
        raise NotImplementedError


def get_gateway() -> Gateway:
    from config.settings import get_settings
    if get_settings().PAYMENT_GATEWAY == "razorpay":
        from payments.razorpay_gateway import RazorpayGateway
        return RazorpayGateway()
    from payments.mock_gateway import MockGateway
    return MockGateway()
