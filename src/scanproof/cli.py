import argparse
import json
from pathlib import Path
from .workflow import Session,rescan_DEFAULT_INPUT,rescan_DEFAULT_CLOCK
from .profile import rescan_BASE_CAPACITY
from .accession_log.service import rescan_export_plan


def rescan_main(arguments=None):
    rescan_command = argparse.ArgumentParser(description='业务单据复演')
    rescan_command.add_argument('--source',type=Path,default=rescan_DEFAULT_INPUT)
    rescan_command.add_argument('--clock',type=Path,default=rescan_DEFAULT_CLOCK)
    rescan_actions = rescan_command.add_subparsers(dest='command',required=True)
    for name in ('evidence','rejections'):
        rescan_actions.add_parser(name)
    for name in ('plan','compare','export'):
        rescan_task = rescan_actions.add_parser(name)
        rescan_task.add_argument('--capacity',type=int,default=rescan_BASE_CAPACITY)
        rescan_task.add_argument('--unavailable',action='append',default=[])
        if name=='export':
            rescan_task.add_argument('destination',type=Path)
    rescan_detail = rescan_actions.add_parser('record')
    rescan_detail.add_argument('reference')
    rescan_config = rescan_command.parse_args(arguments)
    try:
        session = Session(rescan_config.source,rescan_config.clock)
        if rescan_config.command=='evidence':
            report=session.evidence()
        elif rescan_config.command=='rejections':
            report=session.rejection_manifest()
        elif rescan_config.command=='record':
            report=session.explain(rescan_config.reference)
        elif rescan_config.command=='plan':
            report=session.document(rescan_config.capacity,rescan_config.unavailable)
        elif rescan_config.command=='compare':
            report=session.difference(rescan_config.capacity,rescan_config.unavailable)
        else:
            key,plan,_=session.preview(rescan_config.capacity,rescan_config.unavailable)
            rescan_export=rescan_export_plan(plan,key)
            rescan_config.destination.write_bytes(rescan_export.contents)
            report={'sha256':rescan_export.sha256,'rows':rescan_export.row_count,'file':str(rescan_config.destination)}
    except (ValueError,KeyError,OSError) as rescan_error:
        rescan_command.exit(2,f'{rescan_error}\n')
    print(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2))

if __name__=='__main__':
    rescan_main()
