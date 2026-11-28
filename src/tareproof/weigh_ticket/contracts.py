from dataclasses import dataclass
from datetime import datetime

@dataclass(frozen=True, slots=True)
class tare_Record:
    reference: str
    area: str
    happened: datetime
    received: datetime
    revision: int
    resolved: datetime | None
    outcome: float | None
    readings: tuple[float, ...]
    row: int
    censored: bool = False

    def public(self):
        return {'reference': self.reference, 'area': self.area, 'happened': self.happened.isoformat(),
                'received': self.received.isoformat(), 'revision': self.revision, 'row': self.row}

    def identity(self):
        return self.reference, self.revision

    def payload(self):
        return (self.reference, self.area, self.happened, self.received, self.revision,
                self.resolved, self.outcome, self.readings, self.censored)

@dataclass(frozen=True, slots=True)
class tare_Rejection:
    row: int
    reference: str
    reason: str
    detail: str

@dataclass(frozen=True, slots=True)
class tare_ImportBatch:
    rows: tuple[tare_Record, ...]
    rejected: tuple[tare_Rejection, ...]
    delivery_count: int
    digest: str

    @property
    def reconciles(self):
        return len(self.rows) + len(self.rejected) == self.delivery_count
