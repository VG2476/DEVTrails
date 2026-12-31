import db
from channels.base import Channel, ChannelError


class SimulatorChannel(Channel):
    name = "simulator"

    async def send(self, m):
        if await db.scalar("SELECT is_offline FROM simulator_phones WHERE phone = :p", p=m["phone"]):
            raise ChannelError("The phone is offline")
        return "delivered"
