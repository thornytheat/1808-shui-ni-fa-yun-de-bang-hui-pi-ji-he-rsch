import json
from tareproof.cli import tare_main, tare_load_corrections
from tareproof.workflow import Session


def test_label_review_cli_roundtrip(session, tmp_path, capsys):
    pos = next(r for r in session.replay.fit.booked if r.outcome == 1.0)
    correction_file = tmp_path / 'corrections.json'
    correction_file.write_text(json.dumps([
        {'reference': pos.reference, 'corrected_target': 0.0,
         'received': session.clock.scored.isoformat()}]), encoding='utf-8')
    corrections = tare_load_corrections(correction_file)
    assert corrections[0].reference == pos.reference

    tare_main(['label-review', str(correction_file), '--retrain-budget', '3'])
    report = json.loads(capsys.readouterr().out)
    assert report['reproducible'] and report['blocked_reason'] is None
    assert report['retrains_used'] == 1 and report['confirmed']
    assert report['signed_receipts_immutable']


def test_label_review_cli_quarantines_late_correction(session, tmp_path, capsys):
    record = session.replay.fit.booked[0]
    correction_file = tmp_path / 'late.json'
    correction_file.write_text(json.dumps([{
        'reference': record.reference,
        'corrected_target': 1.0 - record.outcome,
        'received': '2026-01-01T00:00:00+08:00'}]), encoding='utf-8')
    tare_main(['label-review', str(correction_file), '--retrain-budget', '2'])
    report = json.loads(capsys.readouterr().out)
    assert report['quarantined_corrections'][0]['reason'] == 'NOT_YET_BOOKED'
    assert len(report['studies']) == 0
