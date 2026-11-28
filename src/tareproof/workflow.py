from dataclasses import asdict
from datetime import datetime
from pathlib import Path
import json
from .profile import tare_CLASSIFICATION, tare_BASE_CAPACITY
from .weigh_ticket.service import tare_reconcile_delivery
from .axle_snap.contracts import tare_Clock
from .axle_snap.service import tare_for_decision, tare_revision_chain, tare_embargo_audit, tare_clock_diagnostics, tare_cutoff_comparison
from .tare_features.service import tare_learn_geometry, tare_signal_row, tare_support_check, tare_perturbation_paths, tare_feature_quality, tare_summarize_feature_flags
from .fraud_forest.service import tare_fit, tare_paired, tare_local_sensitivity, tare_measurement_uncertainty, tare_grouped_fit_effects, tare_attribution_breakdown, tare_scored_revisions, tare_low_high_accounts
from .tare_evaluation.service import tare_calibrate, tare_evaluate, tare_benchmark, tare_audit_residuals, tare_reliability_points, tare_choose_operating_threshold
from .lane_drift.service import tare_watch, tare_conditional_population, tare_isolate_mix, tare_paired_historical_reasons, tare_observable_shift_alerts
from .dispatch_review.service import tare_build_plan, tare_judge, tare_affected, tare_reserve_sensitivity, tare_availability_impact
from .label_review.service import tare_review_mislabels
from .weigh_revisions.service import tare_fingerprint

tare_DATA = Path(__file__).resolve().parents[2]/'sample_data'
tare_DEFAULT_INPUT = tare_DATA/'tareproof-business-export.csv'
tare_DEFAULT_CLOCK = tare_DATA/'decision-window.json'


class Session:
    def __init__(self, source=tare_DEFAULT_INPUT, specification=tare_DEFAULT_CLOCK):
        payload = Path(source).read_bytes()
        raw_clock = json.loads(Path(specification).read_text(encoding='utf-8'))
        self.clock = tare_Clock(*(datetime.fromisoformat(raw_clock[key]) for key in
                             ('opened','fit_end','calibration_end','scored')), raw_clock['embargo_hours'])
        self.source = tare_reconcile_delivery(payload)
        self.replay = tare_for_decision(self.source.rows,self.clock)
        tare_training = tuple(tare_signal_row(row) for row in self.replay.fit.booked)
        cal_rows = tuple(tare_signal_row(row) for row in self.replay.calibration.booked)
        audit_rows = tuple(tare_signal_row(row) for row in self.replay.audit.booked)
        self.training = tare_training
        self.audit = audit_rows
        self.calibration_rows = cal_rows
        self.by_reference = {row.reference:row for row in self.replay.live}
        self.live_signals = {row.reference:tare_signal_row(row) for row in self.replay.live}
        self.geometry = tare_learn_geometry(tare_training)
        self.model = tare_fit(tare_training)
        self.calibration = tare_calibrate(tare_paired(self.model,cal_rows),tare_CLASSIFICATION)
        baseline = tare_benchmark([row.target for row in tare_training if not row.censored],tare_CLASSIFICATION)
        self.validation = tare_evaluate(tare_paired(self.model,audit_rows),self.calibration,baseline,tare_CLASSIFICATION)
        self.shift = tare_watch(tare_training,tuple(self.live_signals.values()),self.geometry)
        self.candidates = tuple(tare_judge(ticket,self.live_signals[ticket.reference],self.calibration,
                                      tare_support_check(self.live_signals[ticket.reference],self.geometry,
                                                    {row.area for row in tare_training}),self.model)
                                for ticket in self.replay.live)
        self.data_key = tare_fingerprint({'payload':self.source.digest,'window':raw_clock,
                                     'estimator':self.model.describe(),'policy':'tareproof-1'})

    def evidence(self):
        return {'source': {'delivered':self.source.delivery_count,'accepted':len(self.source.rows),
                            'rejected':len(self.source.rejected),'digest':self.source.digest},
                'replay':tare_embargo_audit(self.replay),'validation':self.validation.public(),
                'model':self.model.describe(),'calibration':self.calibration.public(),
                'geometry':self.geometry.inspect(),'shift':self.shift.public(),'as_of':self.clock.scored.isoformat()}

    def diagnostics(self):
        incoming = tuple(self.live_signals.values())
        evaluation = tare_paired(self.model,self.audit)
        return {'timeline':tare_clock_diagnostics(self.source.rows,self.replay,self.clock),
                'training_support':tare_feature_quality(self.training,self.geometry),
                'training_residuals':tare_grouped_fit_effects(self.model,self.training),
                'projection_boundaries':tare_low_high_accounts(self.model,incoming),
                'shift_alerts':tare_observable_shift_alerts(incoming,self.training,self.geometry),
                'flagged_signals':tare_summarize_feature_flags(incoming,self.geometry,{row.area for row in self.training}),
                'residuals':tare_audit_residuals(evaluation,self.calibration),
                'reliability':tare_reliability_points(evaluation,self.calibration),
                'operating_threshold':tare_choose_operating_threshold(tare_paired(self.model,self.calibration_rows),self.calibration),
                'outlier_reasons':tare_paired_historical_reasons(incoming,self.geometry,self.training),
                'audited_records':tare_scored_revisions(self.model,self.audit),
                'conditional_drift':tare_conditional_population(self.shift,self.training,incoming),
                'composition':tare_isolate_mix(self.training,incoming),
                'capacity_sensitivity':tare_reserve_sensitivity(self.candidates,tare_BASE_CAPACITY,()),
                'area_impact':tare_availability_impact(self.candidates,tare_BASE_CAPACITY)}

    def preview(self, capacity=tare_BASE_CAPACITY, unavailable=()):
        scenario = {'capacity':capacity,'unavailable':sorted(set(unavailable))}
        plan = tare_build_plan(self.candidates,capacity,scenario['unavailable'])
        key = tare_fingerprint({'source':self.data_key,'scenario':scenario})
        return key, plan, scenario

    def document(self, capacity=tare_BASE_CAPACITY, unavailable=()):
        key,plan,scenario = self.preview(capacity,unavailable)
        return {'scenario':scenario,'fingerprint':key,'summary':plan.summary(),
                'queue':[item.public() for item in plan.queue], 'evidence':self.evidence()}

    def explain(self, reference):
        source = self.by_reference[reference]
        ticket = next(item for item in self.candidates if item.reference==reference)
        return {**ticket.public(),'record':source.public(),
                'revisions':tare_revision_chain(self.source.rows,reference,self.clock.scored),
                'sensitivity':tare_local_sensitivity(self.model,self.live_signals[reference]),
                'measurement_bounds':tare_measurement_uncertainty(self.model,tare_perturbation_paths(source,self.geometry)),
                'importance':tare_attribution_breakdown(self.model,self.live_signals[reference]),
                'cutoff_transition':tare_cutoff_comparison(self.source.rows,reference,self.clock.calibration_end,self.clock.scored)}

    def rejection_manifest(self):
        return [asdict(item) for item in self.source.rejected]

    def difference(self, capacity, unavailable):
        before = self.preview()[1]
        after = self.preview(capacity,unavailable)[1]
        return {'before':before.summary(),'after':after.summary(),'changed':tare_affected(before,after)}

    def review_mislabels(self, corrections, retrain_budget=12, capacity=tare_BASE_CAPACITY, signed_queue=None):
        """复核已签回执中的错标：在重训上限内定位会换位的车，证据不足者留待核。"""
        return tare_review_mislabels(
            corrections, fit_records=self.replay.fit.booked,
            calibration_records=self.replay.calibration.booked,
            live_tickets=self.replay.live, live_signals=self.live_signals,
            geometry=self.geometry, model=self.model, calibration=self.calibration,
            capacity=capacity, retrain_budget=retrain_budget,
            as_of=self.clock.scored, signed_queue=signed_queue)

    def plan_from_signed(self, receipt):
        """从已签回执快照重建只含处置信息的方案，供错标复核复现比对；回执本身不被改写。"""
        from .dispatch_review.contracts import tare_Placement, tare_Plan
        payload = receipt.payload
        if 'queue' not in payload or 'summary' not in payload:
            raise ValueError('签发回执没有方案清单')
        candidates = {item.reference: item for item in self.candidates}
        placements = []
        for row in payload['queue']:
            if row['reference'] not in candidates:
                raise ValueError('回执含本批不存在的单据，无法复现')
            placements.append(tare_Placement(candidates[row['reference']], row['state'],
                                             row['units'], row['position'], tuple(row['resolution'])))
        summary = payload['summary']
        return tare_Plan(summary['capacity'], summary['remaining'], tuple(placements),
                         tuple(sorted(summary['by_area'].items())))
