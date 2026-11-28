from dataclasses import asdict
from datetime import datetime
from pathlib import Path
import json
from .profile import rescan_CLASSIFICATION, rescan_BASE_CAPACITY
from .volume_index.service import rescan_reconcile_delivery
from .scanning_log.contracts import rescan_Clock
from .scanning_log.service import rescan_for_decision, rescan_revision_chain, rescan_embargo_audit, rescan_clock_diagnostics, rescan_cutoff_comparison
from .page_probes.service import rescan_learn_geometry, rescan_signal_row, rescan_support_check, rescan_perturbation_paths, rescan_feature_quality, rescan_summarize_feature_flags
from .missing_boost.service import rescan_fit, rescan_paired, rescan_local_sensitivity, rescan_measurement_uncertainty, rescan_grouped_fit_effects, rescan_attribution_breakdown, rescan_scored_revisions, rescan_low_high_accounts
from .scan_scorecard.service import rescan_calibrate, rescan_evaluate, rescan_benchmark, rescan_audit_residuals, rescan_reliability_points, rescan_choose_operating_threshold
from .scan_scorecard.release import rescan_release_plan
from .scanner_shift.service import rescan_watch, rescan_conditional_population, rescan_isolate_mix, rescan_paired_historical_reasons, rescan_observable_shift_alerts
from .rescan_assignment.service import rescan_build_plan, rescan_judge, rescan_affected, rescan_reserve_sensitivity, rescan_availability_impact
from .accession_log.service import rescan_fingerprint

rescan_DATA = Path(__file__).resolve().parents[2]/'sample_data'
rescan_DEFAULT_INPUT = rescan_DATA/'scanproof-business-export.csv'
rescan_DEFAULT_CLOCK = rescan_DATA/'decision-window.json'


class Session:
    def __init__(self, source=rescan_DEFAULT_INPUT, specification=rescan_DEFAULT_CLOCK):
        payload = Path(source).read_bytes()
        raw_clock = json.loads(Path(specification).read_text(encoding='utf-8'))
        self.clock = rescan_Clock(*(datetime.fromisoformat(raw_clock[key]) for key in
                             ('opened','fit_end','calibration_end','scored')), raw_clock['embargo_hours'])
        self.source = rescan_reconcile_delivery(payload)
        self.replay = rescan_for_decision(self.source.rows,self.clock)
        rescan_training = tuple(rescan_signal_row(row) for row in self.replay.fit.booked)
        cal_rows = tuple(rescan_signal_row(row) for row in self.replay.calibration.booked)
        audit_rows = tuple(rescan_signal_row(row) for row in self.replay.audit.booked)
        self.training = rescan_training
        self.audit = audit_rows
        self.calibration_rows = cal_rows
        self.by_reference = {row.reference:row for row in self.replay.live}
        self.live_signals = {row.reference:rescan_signal_row(row) for row in self.replay.live}
        self.geometry = rescan_learn_geometry(rescan_training)
        self.model = rescan_fit(rescan_training)
        calibration_pairs = rescan_paired(self.model,cal_rows)
        self.calibration = rescan_calibrate(calibration_pairs,rescan_CLASSIFICATION)
        baseline = rescan_benchmark([row.target for row in rescan_training if not row.censored],rescan_CLASSIFICATION)
        audit_pairs = rescan_paired(self.model,audit_rows)
        self.validation = rescan_evaluate(audit_pairs,self.calibration,baseline,rescan_CLASSIFICATION)
        self.release = rescan_release_plan(calibration_pairs,audit_pairs,self.calibration,rescan_CLASSIFICATION)
        self.shift = rescan_watch(rescan_training,tuple(self.live_signals.values()),self.geometry)
        rescan_review = self.release.review_areas()
        self.candidates = tuple(rescan_judge(ticket,self.live_signals[ticket.reference],
                                      self.release.mapping_for(ticket.area),
                                      rescan_support_check(self.live_signals[ticket.reference],self.geometry,
                                                    {row.area for row in rescan_training}),self.model,
                                      ('AREA_AUDIT_UNVERIFIED',) if ticket.area in rescan_review else ())
                                for ticket in self.replay.live)
        self.data_key = rescan_fingerprint({'payload':self.source.digest,'window':raw_clock,
                                     'estimator':self.model.describe(),'policy':'scanproof-2'})

    def evidence(self):
        return {'source': {'delivered':self.source.delivery_count,'accepted':len(self.source.rows),
                            'rejected':len(self.source.rejected),'digest':self.source.digest},
                'replay':rescan_embargo_audit(self.replay),'validation':self.validation.public(),
                'model':self.model.describe(),'calibration':self.calibration.public(),
                'release':self.release.public(),
                'geometry':self.geometry.inspect(),'shift':self.shift.public(),'as_of':self.clock.scored.isoformat()}

    def diagnostics(self):
        incoming = tuple(self.live_signals.values())
        evaluation = rescan_paired(self.model,self.audit)
        return {'timeline':rescan_clock_diagnostics(self.source.rows,self.replay,self.clock),
                'training_support':rescan_feature_quality(self.training,self.geometry),
                'training_residuals':rescan_grouped_fit_effects(self.model,self.training),
                'projection_boundaries':rescan_low_high_accounts(self.model,incoming),
                'shift_alerts':rescan_observable_shift_alerts(incoming,self.training,self.geometry),
                'flagged_signals':rescan_summarize_feature_flags(incoming,self.geometry,{row.area for row in self.training}),
                'residuals':rescan_audit_residuals(evaluation,self.calibration),
                'reliability':rescan_reliability_points(evaluation,self.calibration),
                'operating_threshold':rescan_choose_operating_threshold(rescan_paired(self.model,self.calibration_rows),self.calibration),
                'outlier_reasons':rescan_paired_historical_reasons(incoming,self.geometry,self.training),
                'audited_records':rescan_scored_revisions(self.model,self.audit),
                'conditional_drift':rescan_conditional_population(self.shift,self.training,incoming),
                'composition':rescan_isolate_mix(self.training,incoming),
                'capacity_sensitivity':rescan_reserve_sensitivity(self.candidates,rescan_BASE_CAPACITY,()),
                'area_impact':rescan_availability_impact(self.candidates,rescan_BASE_CAPACITY)}

    def preview(self, capacity=rescan_BASE_CAPACITY, unavailable=()):
        scenario = {'capacity':capacity,'unavailable':sorted(set(unavailable))}
        plan = rescan_build_plan(self.candidates,capacity,scenario['unavailable'])
        key = rescan_fingerprint({'source':self.data_key,'scenario':scenario})
        return key, plan, scenario

    def document(self, capacity=rescan_BASE_CAPACITY, unavailable=()):
        key,plan,scenario = self.preview(capacity,unavailable)
        return {'scenario':scenario,'fingerprint':key,'summary':plan.summary(),
                'queue':[rescan_item.public() for rescan_item in plan.queue], 'evidence':self.evidence()}

    def explain(self, reference):
        source = self.by_reference[reference]
        ticket = next(rescan_item for rescan_item in self.candidates if rescan_item.reference==reference)
        return {**ticket.public(),'record':source.public(),
                'revisions':rescan_revision_chain(self.source.rows,reference,self.clock.scored),
                'sensitivity':rescan_local_sensitivity(self.model,self.live_signals[reference]),
                'measurement_bounds':rescan_measurement_uncertainty(self.model,rescan_perturbation_paths(source,self.geometry)),
                'importance':rescan_attribution_breakdown(self.model,self.live_signals[reference]),
                'cutoff_transition':rescan_cutoff_comparison(self.source.rows,reference,self.clock.calibration_end,self.clock.scored)}

    def rejection_manifest(self):
        return [asdict(rescan_item) for rescan_item in self.source.rejected]

    def difference(self, capacity, unavailable):
        before = self.preview()[1]
        after = self.preview(capacity,unavailable)[1]
        return {'before':before.summary(),'after':after.summary(),'changed':rescan_affected(before,after)}
