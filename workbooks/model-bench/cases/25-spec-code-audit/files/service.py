"""Upload service. Rules: SPEC.md."""
import secrets
from dataclasses import dataclass, field

MAX_SIZE = 5 * 1024 * 1024
LINK_LIFE = 24 * 3600
KEEP = 90 * 24 * 3600


class Conflict(Exception):
    pass


class NotFound(Exception):
    pass


class TooLarge(Exception):
    pass


class QuotaExceeded(Exception):
    pass


@dataclass
class File:
    name: str
    data: bytes
    created: float
    updated: float
    last_read: float | None = None
    file_id: str = field(default_factory=lambda: secrets.token_hex(8))


class Service:
    def __init__(self, clock, quota):
        self.clock = clock
        self.quota = quota
        self.files = {}   # (tenant, folded name) -> File
        self.links = {}   # token -> (tenant, folded name, file_id, created)
        self.audit = []

    def _log(self, action, tenant, name, result):
        self.audit.append((self.clock(), action, tenant, name, result))

    def _used(self, tenant, without=None):
        return sum(len(f.data) for (t, n), f in self.files.items() if t == tenant and n != without)

    def _get(self, tenant, name):
        found = self.files.get((tenant, name.casefold()))
        if found is None:
            raise NotFound(name)
        return found

    def _check_upload(self, tenant, key, data, replace):
        if len(data) > MAX_SIZE:
            raise TooLarge(key)
        if (tenant, key) in self.files and not replace:
            raise Conflict(key)
        if self._used(tenant, without=key) + len(data) > self.quota:
            raise QuotaExceeded(tenant)

    def upload(self, tenant, name, data, replace=False):
        key, now = name.casefold(), self.clock()
        try:
            self._check_upload(tenant, key, data, replace)
        except Exception as err:
            self._log("upload", tenant, name, type(err).__name__)
            raise
        old = self.files.get((tenant, key))
        if old:
            old.data, old.updated = data, now
        else:
            self.files[(tenant, key)] = File(name, data, now, now)
        self._log("upload", tenant, name, "ok")

    def read(self, tenant, name):
        found = self._get(tenant, name)
        found.last_read = self.clock()
        return found.data

    def delete(self, tenant, name):
        self._get(tenant, name)
        del self.files[(tenant, name.casefold())]
        self._log("delete", tenant, name, "ok")

    def share(self, tenant, name):
        try:
            found = self._get(tenant, name)
        except NotFound:
            self._log("share", tenant, name, "NotFound")
            raise
        token = secrets.token_urlsafe(16)
        self.links[token] = (tenant, name.casefold(), found.file_id, self.clock())
        self._log("share", tenant, name, "ok")
        return token

    def open_link(self, token):
        tenant, key, file_id, created = self.links.get(token, (None, None, None, 0))
        found = self.files.get((tenant, key))
        if found is None or found.file_id != file_id or self.clock() - created > LINK_LIFE:
            raise NotFound(token)
        return found.data

    def listing(self, tenant):
        return [f.name for (t, _), f in sorted(self.files.items()) if t == tenant]

    def purge(self):
        now = self.clock()
        for key, f in list(self.files.items()):
            if now - (f.last_read or f.updated) >= KEEP:
                del self.files[key]
