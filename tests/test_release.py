from collections import Counter

import pytest

from scanproof.page_probes.contracts import rescan_Signals
from scanproof.profile import rescan_AREA_NAMES, rescan_BASE_CAPACITY
from scanproof.scan_scorecard.contracts import rescan_Calibration
from scanproof.scan_scorecard.release import (rescan_release_plan, rescan_missed_count,
                                              rescan_confirmed_positives, rescan_mature_pairs)
from scanproof.rescan_assignment.rules import rescan_action_cutoff, rescan_judge
from scanproof.rescan_assignment.service import rescan_build_plan
from scanproof.page_probes.service import rescan_support_check
from scanproof.missing_boost.service import rescan_paired
from scanproof.workflow import Session, rescan_DEFAULT_INPUT, rescan_DEFAULT_CLOCK


def rescan_row(reference, area, target, splice=0., censored=False):
    return rescan_Signals(reference, area, (0.,)*8, (35., 6.5, splice, 8.5), target, censored)


def rescan_perfect_fit_pairs(area, n=8):
    # Estimates equal targets exactly, so the area fit validates as identity.
    return [(float(i % 2), rescan_row(f'{area}-fit-{i}', area, float(i % 2))) for i in range(n)]


rescan_GLOBAL_SHIFTED = rescan_Calibration(0.25, 1., 0.1, 40, 'AFFINE_VALIDATED', True)


def test_missed_count_mirrors_dispatch_cutoff():
    identity = rescan_Calibration(0., 1., 0.1, 10, 'AFFINE_VALIDATED', True)
    positive = rescan_row('A-1', '人事卷', 1., splice=8.)
    assert rescan_action_cutoff(positive.source_values) == pytest.approx(0.38)
    assert rescan_missed_count([(0.35, positive)], identity) == 1
    assert rescan_missed_count([(0.39, positive)], identity) == 0
    assert rescan_missed_count([(0.35, positive)], rescan_GLOBAL_SHIFTED) == 0


def test_confirmed_positives_skip_censored_and_open():
    rows = [rescan_row('A-1', '人事卷', 1.), rescan_row('A-2', '人事卷', 1., censored=True),
            rescan_row('A-3', '人事卷', 0.), rescan_row('A-4', '人事卷', None)]
    pairs = [(0.9, row) for row in rows]
    assert [row.reference for _, row in rescan_confirmed_positives(rescan_mature_pairs(pairs), True)] == ['A-1']


def test_miss_increase_keeps_global_despite_library_gain():
    # TRAP-57: the area whose misses grow on the shared held-out batch keeps the
    # global calibration even though releasing it would shrink library-wide error.
    calibration_pairs = rescan_perfect_fit_pairs('人事卷') + rescan_perfect_fit_pairs('工程卷')
    audit = [(0.35, rescan_row(f'A-pos-{i}', '人事卷', 1., splice=8.)) for i in range(2)]
    audit += [(0.9, rescan_row(f'A-neg-{i}', '人事卷', 0.)) for i in range(6)]
    audit += [(0.9, rescan_row('B-pos-0', '工程卷', 1.))]
    audit += [(0.9, rescan_row(f'B-neg-{i}', '工程卷', 0.)) for i in range(5)]
    audit += [(0.2, rescan_row(f'C-neg-{i}', '历史卷', 0.)) for i in range(3)]
    plan = rescan_release_plan(calibration_pairs, audit, rescan_GLOBAL_SHIFTED, True)
    decisions = {release.area: release for release in plan.releases}
    assert decisions['人事卷'].decision == 'GLOBAL_KEPT'
    assert decisions['人事卷'].area_misses == 2 and decisions['人事卷'].global_misses == 0
    assert decisions['人事卷'].mapping is rescan_GLOBAL_SHIFTED
    assert decisions['工程卷'].decision == 'AREA_RELEASED'
    assert decisions['工程卷'].mapping is not rescan_GLOBAL_SHIFTED
    assert decisions['历史卷'].decision == 'AREA_MANUAL_REVIEW'
    assert plan.review_areas() == {'历史卷'}
    assert plan.released_error < plan.global_only_error


def test_local_fit_counts_only_calibration_window():
    # Held-out volumes judge; they never join the fit.
    calibration_pairs = rescan_perfect_fit_pairs('人事卷', 8)
    audit = [(0.9, rescan_row(f'A-ho-{i}', '人事卷', 1.)) for i in range(5)]
    plan = rescan_release_plan(calibration_pairs, audit, rescan_GLOBAL_SHIFTED, True, areas=('人事卷',))
    release = plan.releases[0]
    assert release.decision == 'AREA_RELEASED'
    assert release.mapping.count == 8
    assert release.confirmed == 5 and release.observed == 5


def test_thin_local_fit_keeps_global():
    calibration_pairs = rescan_perfect_fit_pairs('人事卷', 6)
    audit = [(0.9, rescan_row('A-ho-0', '人事卷', 1.))]
    plan = rescan_release_plan(calibration_pairs, audit, rescan_GLOBAL_SHIFTED, True, areas=('人事卷',))
    release = plan.releases[0]
    assert release.decision == 'GLOBAL_KEPT' and release.local_status == 'LOW_SUPPORT'
    assert release.area_misses is None and release.mapping is rescan_GLOBAL_SHIFTED


def test_no_confirmed_positives_routes_area_to_manual():
    # TRAP-58: no confirmed missing-page sample in the held-out batch → manual review.
    global_mapping = rescan_Calibration(0., 1., 0.1, 40, 'AFFINE_VALIDATED', True)
    calibration_pairs = rescan_perfect_fit_pairs('人事卷')
    audit = [(0.2, rescan_row(f'A-neg-{i}', '人事卷', 0.)) for i in range(3)]
    plan = rescan_release_plan(calibration_pairs, audit, global_mapping, True, areas=('人事卷', '工程卷'))
    first, second = plan.releases
    assert first.decision == 'AREA_MANUAL_REVIEW' and first.confirmed == 0 and first.observed == 3
    assert first.global_misses is None and first.mapping is global_mapping
    assert second.decision == 'AREA_MANUAL_REVIEW' and second.observed == 0
    assert plan.review_areas() == {'人事卷', '工程卷'}


def test_empty_windows_route_every_area_to_manual():
    global_mapping = rescan_Calibration(0., 1., 1., 0, 'NO_LABELS', True)
    plan = rescan_release_plan((), (), global_mapping, True)
    assert plan.global_only_error is None and plan.released_error is None
    assert plan.review_areas() == set(rescan_AREA_NAMES)


def test_dispatch_uses_released_probabilities_and_bands(session):
    raw_scores = {row.reference: score for score, row in rescan_paired(session.model, session.live_signals.values())}
    assert raw_scores
    for candidate in session.candidates:
        mapping = session.release.mapping_for(candidate.area)
        assert candidate.prediction == round(mapping.apply(raw_scores[candidate.reference]), 6)
        low, high = mapping.band(raw_scores[candidate.reference])
        assert candidate.band == (round(low, 6), round(high, 6))


def test_unverified_area_candidate_goes_manual_without_minutes(session):
    # TRAP-58: an unverified area routes to manual review and reserves no scanner minutes.
    ticket = session.replay.live[0]
    signal = session.live_signals[ticket.reference]
    support = rescan_support_check(signal, session.geometry, {row.area for row in session.training})
    candidate = rescan_judge(ticket, signal, session.calibration, support, session.model,
                             ('AREA_AUDIT_UNVERIFIED',))
    plan = rescan_build_plan([candidate], rescan_BASE_CAPACITY)
    placement = plan.queue[0]
    assert placement.state == 'manual' and placement.units == 0
    assert plan.remaining == rescan_BASE_CAPACITY


def test_release_evaluation_matches_audit_window(session):
    mature = Counter(row.area for row in session.audit if row.target is not None and not row.censored)
    support = Counter(row.area for row in session.calibration_rows)
    audit_refs = {row.reference for row in session.audit}
    assert not (audit_refs & {row.reference for row in session.calibration_rows})
    for release in session.release.releases:
        assert release.observed == mature[release.area]
        if release.decision == 'AREA_RELEASED':
            assert release.mapping.count == support[release.area]


def test_manual_review_areas_reserve_no_scanner_minutes(session):
    review = session.release.review_areas()
    plan = rescan_build_plan(session.candidates, rescan_BASE_CAPACITY)
    for placement in plan.queue:
        if placement.candidate.area in review:
            assert placement.state == 'manual' and placement.units == 0
            assert 'AREA_AUDIT_UNVERIFIED' in placement.resolution
    assert sum(item.units for item in plan.queue) + plan.remaining == rescan_BASE_CAPACITY


def test_late_closure_leaves_release_unchanged(tmp_path):
    # A closure received after the scoring time only affects later estimates.
    base = Session()
    anchor = base.audit[0]
    original = rescan_DEFAULT_INPUT.read_text(encoding='utf-8-sig').rstrip('\n')
    late = (f'{anchor.reference},{anchor.area},2025-12-20T00:00:00+08:00,2025-12-30T00:00:00+08:00,2,'
            '2025-12-30T01:00:00+08:00,0.00000,0,10.0,1.0,1.0,5.0')
    modified = tmp_path/'late-delivery.csv'
    modified.write_text(original + '\n' + late + '\n', encoding='utf-8')
    altered = Session(modified, rescan_DEFAULT_CLOCK)
    assert altered.release.public() == base.release.public()
    assert altered.validation.public() == base.validation.public()
    assert [item.public() for item in altered.candidates] == [item.public() for item in base.candidates]
