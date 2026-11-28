from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class tare_Calibration:
    bias: float
    slope: float
    radius: float
    count: int
    status: str
    classification: bool

    def apply(self, forecast):
        value = self.bias + self.slope * forecast
        return max(0., min(1., value)) if self.classification else max(0., value)

    def band(self, forecast):
        adjusted = self.apply(forecast)
        low = max(0., adjusted - self.radius)
        high = min(1., adjusted + self.radius) if self.classification else adjusted + self.radius
        return low, high

    def public(self):
        return dict(offset=self.bias, scale=self.slope, residual_width=self.radius,
                    samples=self.count, status=self.status)

@dataclass(frozen=True, slots=True)
class tare_Validation:
    metric: str
    model: float | None
    baseline: float | None
    count: int
    positive: int
    covered: int
    average_precision: float | None
    strata: tuple[dict, ...]

    def public(self):
        return {'metric': self.metric, 'model': self.model, 'baseline': self.baseline,
                'count': self.count, 'positives': self.positive, 'covered': self.covered,
                'average_precision': self.average_precision, 'strata': list(self.strata)}
