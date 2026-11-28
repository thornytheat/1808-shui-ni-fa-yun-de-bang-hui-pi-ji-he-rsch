from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True, slots=True)
class tare_Signals:
    reference: str
    area: str
    number: tuple[float, ...]
    source_values: tuple[float, ...]
    target: float | None
    censored: bool = False

    def vector(self):
        return np.asarray(self.number, dtype=np.float64)

@dataclass(frozen=True, slots=True)
class tare_Scaling:
    centers: tuple[float, ...]
    scales: tuple[float, ...]
    constant: tuple[str, ...]
    sample_size: int

    def inspect(self):
        return {'center': self.centers, 'scale': self.scales, 'constant': self.constant, 'n': self.sample_size}

@dataclass(frozen=True, slots=True)
class tare_Support:
    novelty: float
    reasons: tuple[str, ...]
    contributing: tuple[str, ...]

    @property
    def accepted(self):
        return len(self.reasons) == 0
