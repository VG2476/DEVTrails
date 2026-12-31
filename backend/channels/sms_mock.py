from channels.base import Channel


class SmsMockChannel(Channel):
    """Stands in for a text message. Texts can't have buttons."""
    name = "sms"

    async def send(self, m):
        return "delivered"
