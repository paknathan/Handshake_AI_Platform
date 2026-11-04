"""
Base class for the document types in this package.

Each subclass lists its fields and which of them need converting for MongoDB
(BSON has no date-only, time-only, or fixed-point decimal type). Objects behave
like the old SQLAlchemy rows -- plain attributes -- so schemas and services can
keep reading `student.name` or `job.company.name`. Relations such as `job.company`
are filled in by the service that loaded the document.
"""
from datetime import date, datetime, time, timezone
from decimal import Decimal
from enum import Enum

from bson.decimal128 import Decimal128


def now() -> datetime:
    """Current UTC time at millisecond precision, which is all MongoDB stores -- so a document
    that was just created equals the same document read back later."""
    moment = datetime.now(timezone.utc)
    return moment.replace(microsecond=moment.microsecond // 1000 * 1000)


def today() -> date:
    return date.today()


class Document:
    collection: str = ""
    fields: tuple[str, ...] = ()
    date_fields: tuple[str, ...] = ()      # stored as midnight-UTC datetime
    time_fields: tuple[str, ...] = ()      # stored as "HH:MM:SS"
    decimal_fields: tuple[str, ...] = ()   # stored as Decimal128
    enum_fields: dict = {}                 # field -> Enum class, stored as the value
    defaults: dict = {}                    # field -> default (callable ok) applied on insert
    transient: tuple[str, ...] = ()        # relations a service fills in; never stored

    def __init__(self, **values):
        unknown = set(values) - set(self.fields)
        if unknown:
            raise TypeError(f"{type(self).__name__} has no field(s) {sorted(unknown)}")
        for name in self.fields:
            if name in values:
                value = self.normalize(name, values[name])
            else:
                default = self.defaults.get(name)
                value = default() if callable(default) else default
            setattr(self, name, value)

    @classmethod
    def normalize(cls, name: str, value):
        """What a value looks like after a round trip through MongoDB, so a document that was
        just created or updated equals one read back later (salaries have exactly 2 decimals)."""
        if value is not None and name in cls.decimal_fields:
            return Decimal(str(value)).quantize(Decimal("0.01"))
        return value

    # ---------- MongoDB <-> Python ----------

    @classmethod
    def encode(cls, values: dict) -> dict:
        out = {}
        for name, value in values.items():
            if value is None:
                out[name] = None
            elif name in cls.date_fields:
                out[name] = datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
            elif name in cls.time_fields:
                out[name] = value.strftime("%H:%M:%S")
            elif name in cls.decimal_fields:
                out[name] = Decimal128(Decimal(str(value)).quantize(Decimal("0.01")))  # NUMERIC(_, 2) as in Lab 1
            elif name in cls.enum_fields:
                out[name] = value.value if isinstance(value, Enum) else cls.enum_fields[name](value).value
            else:
                out[name] = value
        return out

    def to_mongo(self) -> dict:
        raw = self.encode({name: getattr(self, name) for name in self.fields
                           if name != "id" and name not in self.transient})
        raw["_id"] = self.id
        return raw

    @classmethod
    def from_mongo(cls, raw: dict):
        values = {}
        for name in cls.fields:
            value = raw.get("_id") if name == "id" else raw.get(name)
            if value is not None:
                if name in cls.date_fields:
                    value = value.date()
                elif name in cls.time_fields:
                    value = time.fromisoformat(value)
                elif name in cls.decimal_fields:
                    value = value.to_decimal() if isinstance(value, Decimal128) else Decimal(str(value))
                elif name in cls.enum_fields:
                    value = cls.enum_fields[name](value)
            values[name] = value
        obj = cls.__new__(cls)
        for name in cls.fields:
            setattr(obj, name, values.get(name))
        return obj

    def __repr__(self):
        return f"<{type(self).__name__} id={getattr(self, 'id', None)}>"
