import sys,shutil,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root),str(next((root/'core/engine').glob('07*/v016*/tests')))]
import server,test_writing_b as fixture
server.HOME=root/'.codex-task-temp'/('browser-'+sys.argv[2])
p=server.project(sys.argv[1])
server.engine.prepare(p)
f=p/'engine'/server.engine.CONTROL/'runs_funnel/study'
f.mkdir(exist_ok=True,parents=True)
server.save(f/'research_handoff.json',{'winner':'C01','test':True})
formal=f.parents[1]/'runs_candidate/study_C01_formal'
formal.mkdir(parents=True,exist_ok=True)
server.save(formal/'staged_topic.json',{'status':'frozen','test':True})
server.save(formal/'s08_topic.json',{'test':True})
old=fixture.typeset_work_dir
def capture(work):
    shutil.copytree(work,p/'writing',dirs_exist_ok=True)
    return old(work)
fixture.typeset_work_dir=capture
fixture.WritingB3PipelineTest('test_end_to_end_b3_pipeline').test_end_to_end_b3_pipeline()
server.save(p/'project.json',dict(server.read(p/'project.json'),status='等待继续'))
print(server.view(p)['actions'])

