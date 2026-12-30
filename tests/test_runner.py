import sys
import pytest
from siliconguard.runner import run

def test_command_success(tmp_path):
    p=tmp_path/'ok.log';assert run([sys.executable,'-c','print("actual test")'],p)['exit_code']==0;assert 'actual test' in p.read_text()

def test_command_failure(tmp_path):
    p=tmp_path/'fail.log'
    with pytest.raises(RuntimeError,match='exited 7'):run([sys.executable,'-c','raise SystemExit(7)'],p)
    assert p.exists()

def test_timeout(tmp_path):
    with pytest.raises(RuntimeError,match='timed out'):run([sys.executable,'-c','import time;time.sleep(10)'],tmp_path/'timeout.log',timeout=.05)
