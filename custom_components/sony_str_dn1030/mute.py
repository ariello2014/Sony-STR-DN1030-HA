"""Keep the last confirmed mute state through incomplete receiver reads."""
import asyncio


async def confirm_mute_state(previous, observed, read_mute):
    """Retain known state on errors and confirm an external unmute."""
    if observed is None:
        return previous
    if previous is True and observed is False:
        await asyncio.sleep(0.5)
        if await read_mute() is not False:
            return True
    return observed
