"""Explicit commands, bounded execution, no shell interpolation."""
import json,os,shutil,signal,subprocess,sys,time,shlex
from pathlib import Path
from .artifacts import inventory,sha

TOOLS=('python3','tclsh','iverilog','vvp','yosys','openroad','openlane','magic','netgen','klayout','docker','nix')
DESIGNS={'sg_alu32','sg_mac','sg_rv32'}

def doctor(): return {name:shutil.which(name) for name in TOOLS}

def run(args,log,timeout=600,cwd=None):
    log=Path(log);log.parent.mkdir(parents=True,exist_ok=True)
    started=time.monotonic()
    with log.open('xb') as out:
        p=subprocess.Popen(args,cwd=cwd,stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        try: code=p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGKILL);p.wait();raise RuntimeError(f'timed out: {log}')
    if code: raise RuntimeError(f'command exited {code}: {log}')
    return {'argv':args,'exit_code':code,'elapsed_s':round(time.monotonic()-started,3)}

def simulate(root,design,output):
    if design not in DESIGNS: raise ValueError('unsupported design')
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    binary=str((output/'sim.vvp').resolve())
    run(['iverilog','-g2012','-s','tb','-o',binary,str(root/'rtl'/design/f'{design}.v'),str(root/'testbenches'/f'{design}_tb.v')],output/'compile.log')
    run(['vvp',binary],output/'simulation.log')
    if 'PASS' not in (output/'simulation.log').read_text().splitlines(): raise RuntimeError('testbench PASS marker absent')
    return 'RTL_SIMULATION_PASSED'

def baseline(root,design,output,dockerized=False,timeout=7200):
    if design not in DESIGNS: raise ValueError('unsupported design')
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    shutil.copy(root/'rtl'/design/f'{design}.v',output)
    shutil.copy(root/'configs/designs'/f'{design}.json',output/'config.json')
    initial=inventory(output)
    command=[sys.executable,'-m','openlane']+(['--dockerized'] if dockerized else [])+['--run-tag','baseline',str(output/'config.json')]
    if dockerized and not sys.stdin.isatty():
        command=['script','-q','-e','-c',shlex.join(command),'/dev/null']
    execution=run(command,output/'flow.log',timeout,cwd=output)
    final=output/'runs'/'baseline'/'final'
    if not final.is_dir(): raise RuntimeError('flow did not produce final directory')
    result=inventory(final)
    if not any(n.endswith('.gds') for n in result): raise RuntimeError('no GDS artifact')
    if not any(n.endswith('.odb') for n in result): raise RuntimeError('no ODB artifact')
    for name,digest in initial.items():
        if sha(output/name)!=digest: raise RuntimeError('golden input drift')
    manifest={'status':'FLOW_EXECUTED_NOT_VERIFIED','design':design,'input_hashes':initial,'execution':execution,'final_hashes':result}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');return manifest
