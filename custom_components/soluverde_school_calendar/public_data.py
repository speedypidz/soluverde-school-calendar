"""Independent, persistent cache per public holiday territory."""

import asyncio
from datetime import datetime, timedelta
import logging

from aiohttp import ClientError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .holidays import public_index

_LOGGER = logging.getLogger(__name__)


class PublicData:
    def __init__(self, hass, area):
        self.hass = hass
        self.area = area
        self.lock = asyncio.Lock()
        self.store = Store(hass, 1, f"{DOMAIN}.public.{area}")
        self.index = {}
        self.synced = None
        self.retry = None
        self.loaded = False

    async def refresh(self, today, *, force=False):
        previous = self.synced
        async with self.lock:
            if force and previous != self.synced:
                return True
            now = dt_util.utcnow()
            if not self.loaded:
                cached = await self.store.async_load()
                if cached:
                    try:
                        stamp = datetime.fromisoformat(cached["synced"])
                        if stamp.tzinfo is None or stamp > now:
                            raise ValueError("Invalid timestamp")
                        self.index = public_index(cached["rows"], self.area, stamp.year)
                        self.synced = stamp
                    except (ValueError, KeyError, TypeError):
                        _LOGGER.warning("Invalid cached public holidays for %s", self.area)
                self.loaded = True
            if not force and self.synced and now - self.synced < timedelta(days=1) and today.year in self.index:
                return
            if not force and self.retry and now < self.retry:
                return
            url = f"https://calendrier.api.gouv.fr/jours-feries/{self.area}.json"
            try:
                async with asyncio.timeout(12):
                    async with async_get_clientsession(self.hass).get(url) as response:
                        response.raise_for_status()
                        rows = await response.json(content_type=None)
                index = public_index(rows, self.area, today.year)
                if any(year >= today.year and year not in index for year in self.index):
                    raise ValueError("Public holiday coverage regressed")
                await self.store.async_save({"synced": now.isoformat(), "rows": rows})
            except (ClientError, TimeoutError, ValueError, TypeError, OSError) as exc:
                self.retry = now + timedelta(minutes=5)
                _LOGGER.warning("Cannot refresh public holidays for %s: %s", self.area, exc)
                return False
            self.index, self.synced, self.retry = index, now, None
            return True
