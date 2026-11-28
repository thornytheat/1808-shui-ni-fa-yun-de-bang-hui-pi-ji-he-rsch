from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class tare_LabelCorrection:
    """一笔针对训练窗单据错标的纠错记录（入账后才允许进入复核）。"""
    reference: str
    corrected_target: float
    received: datetime

    def public(self):
        return {'reference': self.reference, 'corrected_target': self.corrected_target,
                'received': self.received.isoformat()}


@dataclass(frozen=True, slots=True)
class tare_CorrectionQuarantine:
    reference: str
    reason: str
    detail: str

    def public(self):
        return {'reference': self.reference, 'reason': self.reason, 'detail': self.detail}


@dataclass(frozen=True, slots=True)
class tare_PlacementMove:
    reference: str
    from_state: str
    to_state: str
    from_position: int | None
    to_position: int | None
    units_delta: int

    @property
    def displaced(self):
        """被挤出或补进名单（状态改变），还是仅在名单内换位。"""
        return self.from_state != self.to_state

    def public(self):
        return {'reference': self.reference, 'from': self.from_state, 'to': self.to_state,
                'from_position': self.from_position, 'to_position': self.to_position,
                'units_delta': self.units_delta, 'displaced': self.displaced}


@dataclass(frozen=True, slots=True)
class tare_MislabelStudy:
    """一组错标同时重训后的回放结果。"""
    corrections: tuple[str, ...]
    retrain_index: int
    moves: tuple[tare_PlacementMove, ...]

    def affected_references(self):
        return tuple(move.reference for move in self.moves)

    def public(self):
        return {'corrections': list(self.corrections), 'retrain_index': self.retrain_index,
                'affected': [move.public() for move in self.moves],
                'displaced': [move.reference for move in self.moves if move.displaced],
                'reordered': [move.reference for move in self.moves if not move.displaced]}


@dataclass(frozen=True, slots=True)
class tare_MislabelVerdict:
    reference: str
    verdict: str          # confirmed（证据充分）/ pending（证据不足，留待核）
    attributed: tuple[str, ...]
    moves: tuple[tare_PlacementMove, ...]
    note: str

    def public(self):
        return {'reference': self.reference, 'verdict': self.verdict,
                'attributed_corrections': list(self.attributed),
                'moves': [move.public() for move in self.moves], 'note': self.note}


@dataclass(frozen=True, slots=True)
class tare_LabelReviewReport:
    reproducible: bool
    blocked_reason: str | None
    retrain_budget: int
    retrains_used: int
    admitted: tuple[tare_LabelCorrection, ...]
    quarantined: tuple[tare_CorrectionQuarantine, ...]
    studies: tuple[tare_MislabelStudy, ...]
    unstudied_singletons: tuple[str, ...]
    verdicts: tuple[tare_MislabelVerdict, ...]
    receipts_touched: bool
    baseline_verified: bool = True

    def confirmed_verdicts(self):
        return tuple(verdict for verdict in self.verdicts if verdict.verdict == 'confirmed')

    def pending_verdicts(self):
        return tuple(verdict for verdict in self.verdicts if verdict.verdict == 'pending')

    @property
    def confirmed(self):
        return [verdict.reference for verdict in self.verdicts if verdict.verdict == 'confirmed']

    @property
    def pending(self):
        return [verdict.reference for verdict in self.verdicts if verdict.verdict == 'pending']

    @property
    def signed_receipts_immutable(self):
        return not self.receipts_touched

    def public(self):
        return {'reproducible': self.reproducible, 'blocked_reason': self.blocked_reason,
                'baseline_verified': self.baseline_verified,
                'retrain_budget': self.retrain_budget, 'retrains_used': self.retrains_used,
                'admitted_corrections': [item.public() for item in self.admitted],
                'quarantined_corrections': [item.public() for item in self.quarantined],
                'studies': [study.public() for study in self.studies],
                'unstudied_singletons': list(self.unstudied_singletons),
                'vehicles': [verdict.public() for verdict in self.verdicts],
                'confirmed': self.confirmed,
                'pending': self.pending,
                'signed_receipts_immutable': not self.receipts_touched}
