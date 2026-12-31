"""How a message reaches a worker. Phones linked to Telegram use it; all others use the website's simulator."""


class ChannelError(Exception):
    """The message could not be delivered this way."""


class Busy(Exception):
    """The service asked us to wait. Nothing was sent, so the message goes back in the queue."""
    def __init__(self, wait: float):
        super().__init__(f"asked to wait {wait:.0f} s")
        self.wait = wait


class Channel:
    name = ""

    async def send(self, m: dict) -> str:
        """Deliver one row of the messages table, returning its new status: sent or delivered."""
        raise NotImplementedError

    async def refresh(self, m: dict) -> None:
        """Redraw a message that was already delivered, where the channel allows it."""


async def channel_for(phone: str) -> Channel:
    import db
    from config.settings import get_settings
    if get_settings().CHAT_CHANNEL == "telegram" and await db.scalar("SELECT COUNT(*) FROM telegram_links WHERE phone = :p", p=phone):
        from channels.telegram import TelegramChannel
        return TelegramChannel()
    from channels.simulator import SimulatorChannel
    return SimulatorChannel()
