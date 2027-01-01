import argparse,json,sys
from pathlib import Path
from .runner import doctor,simulate,baseline
from .artifacts import Store
from .demo import demonstration

def main(argv=None):
    p=argparse.ArgumentParser(prog='siliconguard');p.add_argument('--root',type=Path,default=Path.cwd());s=p.add_subparsers(dest='cmd',required=True)
    s.add_parser('doctor');s.add_parser('demo')
    for command in ('simulate','baseline'):
        sub=s.add_parser(command);sub.add_argument('--design',choices=['sg_alu32','sg_mac','sg_rv32'],required=True);sub.add_argument('--output',type=Path,required=True)
        if command=='baseline':sub.add_argument('--dockerized',action='store_true');sub.add_argument('--timeout',type=int,default=7200)
    sub=s.add_parser('checkpoint');sub.add_argument('--store',type=Path,required=True);sub.add_argument('--source',type=Path,required=True)
    sub=s.add_parser('restore');sub.add_argument('--store',type=Path,required=True);sub.add_argument('--id',required=True);sub.add_argument('--destination',type=Path,required=True)
    a=p.parse_args(argv)
    try:
        if a.cmd=='doctor':
            data=doctor();print(json.dumps(data,indent=2));return 0 if all(data[x] for x in ('tclsh','iverilog','vvp','yosys','openroad','openlane','magic','netgen')) else 2
        if a.cmd=='demo': print(json.dumps(demonstration(),indent=2));return 0
        if a.cmd=='simulate': result=simulate(a.root.resolve(),a.design,a.output)
        elif a.cmd=='baseline': result=baseline(a.root.resolve(),a.design,a.output,a.dockerized,a.timeout)
        elif a.cmd=='checkpoint':result=Store(a.store).capture(a.source)
        else:Store(a.store).restore(a.id,a.destination);result='RESTORED_NOT_VERIFIED'
        print(json.dumps(result,indent=2));return 0
    except (OSError,ValueError,RuntimeError) as e:print(f'ERROR: {e}',file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
