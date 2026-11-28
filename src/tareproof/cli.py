import argparse
import json
from datetime import datetime
from pathlib import Path
from .workflow import Session,tare_DEFAULT_INPUT,tare_DEFAULT_CLOCK
from .profile import tare_BASE_CAPACITY
from .weigh_revisions.service import tare_export_plan
from .label_review.contracts import tare_LabelCorrection


def tare_load_corrections(path):
    payload = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(payload, list):
        raise ValueError('纠错清单须为 JSON 数组，每项含 reference、corrected_target、received')
    return tuple(tare_LabelCorrection(item['reference'], float(item['corrected_target']),
                                      datetime.fromisoformat(item['received']))
                 for item in payload)


def tare_main(arguments=None):
    tare_command = argparse.ArgumentParser(description='业务单据复演')
    tare_command.add_argument('--source',type=Path,default=tare_DEFAULT_INPUT)
    tare_command.add_argument('--clock',type=Path,default=tare_DEFAULT_CLOCK)
    tare_actions = tare_command.add_subparsers(dest='command',required=True)
    for name in ('evidence','rejections'):
        tare_actions.add_parser(name)
    for name in ('plan','compare','export'):
        tare_task = tare_actions.add_parser(name)
        tare_task.add_argument('--capacity',type=int,default=tare_BASE_CAPACITY)
        tare_task.add_argument('--unavailable',action='append',default=[])
        if name=='export':
            tare_task.add_argument('destination',type=Path)
    tare_detail = tare_actions.add_parser('record')
    tare_detail.add_argument('reference')
    tare_review = tare_actions.add_parser('label-review')
    tare_review.add_argument('corrections',type=Path,help='纠错清单 JSON：[{reference,corrected_target,received}]')
    tare_review.add_argument('--retrain-budget',type=int,default=12)
    tare_review.add_argument('--capacity',type=int,default=tare_BASE_CAPACITY)
    tare_review.add_argument('--signed-revision',type=int,default=None,help='已签回执版本；提供则先复现其队列')
    tare_config = tare_command.parse_args(arguments)
    try:
        session = Session(tare_config.source,tare_config.clock)
        if tare_config.command=='evidence':
            report=session.evidence()
        elif tare_config.command=='rejections':
            report=session.rejection_manifest()
        elif tare_config.command=='record':
            report=session.explain(tare_config.reference)
        elif tare_config.command=='plan':
            report=session.document(tare_config.capacity,tare_config.unavailable)
        elif tare_config.command=='compare':
            report=session.difference(tare_config.capacity,tare_config.unavailable)
        elif tare_config.command=='label-review':
            corrections = tare_load_corrections(tare_config.corrections)
            signed_queue = None
            if tare_config.signed_revision is not None:
                from .api import tare_storage
                receipt = tare_storage().revision(tare_config.signed_revision)
                if receipt is None:
                    raise ValueError(f'已签回执版本 {tare_config.signed_revision} 不存在')
                signed_queue = session.plan_from_signed(receipt)
            outcome = session.review_mislabels(corrections, retrain_budget=tare_config.retrain_budget,
                                               capacity=tare_config.capacity, signed_queue=signed_queue)
            report = outcome.public()
        else:
            key,plan,_=session.preview(tare_config.capacity,tare_config.unavailable)
            tare_export=tare_export_plan(plan,key)
            tare_config.destination.write_bytes(tare_export.contents)
            report={'sha256':tare_export.sha256,'rows':tare_export.row_count,'file':str(tare_config.destination)}
    except (ValueError,KeyError,OSError) as tare_error:
        tare_command.exit(2,f'{tare_error}\n')
    print(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2))

if __name__=='__main__':
    tare_main()
