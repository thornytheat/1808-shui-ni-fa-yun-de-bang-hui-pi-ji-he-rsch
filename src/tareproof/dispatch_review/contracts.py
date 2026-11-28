from dataclasses import dataclass, replace

@dataclass(frozen=True, slots=True)
class tare_Candidate:
    reference: str
    area: str
    prediction: float
    band: tuple[float,float]
    request: int
    priority: float
    reasons: tuple[str,...]
    cutoff: float
    signals: tuple[dict,...]
    deadline: int
    source_revision: int

    def public(self):
        return {'reference': self.reference, 'area': self.area, 'prediction': self.prediction,
                'band': self.band, 'request': self.request, 'priority': self.priority, 'reasons': self.reasons,
                'cutoff': self.cutoff, 'signals': self.signals, 'deadline': self.deadline,
                'source_revision': self.source_revision}

@dataclass(frozen=True, slots=True)
class tare_Placement:
    candidate: tare_Candidate
    state: str
    units: int
    position: int | None
    resolution: tuple[str,...]

    def public(self):
        return {**self.candidate.public(), 'state': self.state, 'units': self.units,
                'position': self.position, 'resolution': self.resolution}

@dataclass(frozen=True, slots=True)
class tare_Plan:
    budget: int
    remaining: int
    queue: tuple[tare_Placement,...]
    area_usage: tuple[tuple[str,int],...]

    def summary(self):
        tare_totals = {}
        for item in self.queue:
            tare_totals[item.state] = tare_totals.get(item.state, 0) + 1
        return {'capacity': self.budget, 'used': self.budget-self.remaining, 'remaining': self.remaining,
                'states': tare_totals, 'by_area': dict(self.area_usage), 'total': len(self.queue)}
