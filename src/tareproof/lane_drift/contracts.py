from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class tare_FeatureShift:
    column: str
    divergence: float
    training_count: int
    live_count: int
    reference_buckets: tuple[int, ...]
    current_buckets: tuple[int, ...]
    cuts: tuple[float, ...]

    def public(self):
        return {'feature': self.column, 'psi': self.divergence, 'training_count': self.training_count,
                'live_count': self.live_count, 'reference_buckets': self.reference_buckets,
                'current_buckets': self.current_buckets, 'cuts': self.cuts}

@dataclass(frozen=True, slots=True)
class tare_ShiftReport:
    features: tuple[tare_FeatureShift, ...]
    areas: tuple[dict, ...]
    level: str
    reviewed: int
    abnormal: int

    def public(self):
        return {'features': [shift.public() for shift in self.features], 'areas': self.areas,
                'level': self.level, 'live_count': self.reviewed, 'outside': self.abnormal}
