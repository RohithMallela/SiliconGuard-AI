import shutil,subprocess
from pathlib import Path
import pytest
SCRIPT=Path(__file__).resolve().parents[1]/'eda/tcl/parse_timing_area.tcl'
pytestmark=pytest.mark.skipif(not shutil.which('tclsh'),reason='Tcl unavailable')

def invoke(tmp_path,data):
    inp=tmp_path/'input.tsv';out=tmp_path/'output.csv';inp.write_text(data)
    return subprocess.run(['tclsh',str(SCRIPT),str(inp),str(out)],capture_output=True,text=True),out

def test_valid(tmp_path):
    r,out=invoke(tmp_path,'setup_ws_ns\t-2.5e-1\nhold_ws_ns\t0.1\ncell_area_um2\t123.4\n');assert r.returncode==0,r.stderr;assert 'setup_ws_ns,-0.25' in out.read_text()

@pytest.mark.parametrize('text',['setup_ws_ns\t0\n','setup_ws_ns\t0\nhold_ws_ns\tNaN\ncell_area_um2\t1\n','setup_ws_ns\t0\nhold_ws_ns\t0\ncell_area_um2\t-1\n','setup_ws_ns\t0\nsetup_ws_ns\t1\nhold_ws_ns\t0\ncell_area_um2\t1\n','setup_ws_ns\t0\nhold_ws_ns\t0\ncell_area_um2\t1e999\n'])
def test_invalid(tmp_path,text):
    r,out=invoke(tmp_path,text);assert r.returncode!=0;assert not out.exists()
