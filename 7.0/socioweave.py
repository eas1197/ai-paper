"""Run the original CLI with a project-local engine, or verify archived TRACE in a temporary copy."""
import argparse, os, subprocess, sys, tempfile, shutil, hashlib, json
from pathlib import Path
from backend import engine
from server import ROOT, HOME, project

def verify():
    # V005 checks the existence of a historical report. Never store it in product sources.
    temp=ROOT/'.codex-task-temp'
    temp.mkdir(exist_ok=True)
    archive=json.loads((ROOT/'docs/inventory.json').read_text('utf8'))
    with tempfile.TemporaryDirectory(dir=temp) as folder:
        copy=Path(folder)/'engine'
        shutil.copytree(engine.TEMPLATE,copy)
        key=next(k for k in archive if k.endswith('/cgss23_edu_internet_20261118/stage_04/attempt_007/gate_report.json'))
        raw=subprocess.check_output(['git','show','e556bed:'+key],cwd=ROOT)
        if hashlib.sha256(raw).hexdigest()!=archive[key][1]:
            if hashlib.sha256(raw.replace(b'\n',b'\r\n')).hexdigest()!=archive[key][1]:
                raise ValueError('历史证据哈希不符')
        path=copy/key
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(raw)
        return subprocess.call([sys.executable,'-B',str(copy/'socioweave.py'),'validate','validate'],cwd=copy)

def main():
    args=sys.argv[1:]
    if args==['validate','validate']:return verify()
    if args[:1]==['--project']:
        p=project(args[1])
        args=args[2:]
    else:
        p=HOME/'cli'
        p.mkdir(parents=True,exist_ok=True)
    work=engine.prepare(p)
    if args[:1]==['quant']:
        tool=work/'06_数据方法与分析/v004_第4版/tools/stage06.py'
        args=args[1:]
    else:tool=work/'socioweave.py'
    return subprocess.call([sys.executable,'-B',str(tool),*args],cwd=work,
                           env=dict(os.environ,PYTHONUTF8='1'))

if __name__=='__main__':sys.exit(main())
