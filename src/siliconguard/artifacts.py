"""Content-addressed file snapshots; verify before restoring to a new directory."""
import hashlib,json,os,shutil,tempfile
from pathlib import Path

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''): h.update(block)
    return h.hexdigest()

def inventory(root):
    root=Path(root)
    if not root.is_dir() or root.is_symlink(): raise ValueError('real directory required')
    files={}
    for p in sorted(root.rglob('*')):
        if p.is_symlink() or not (p.is_file() or p.is_dir()): raise ValueError(f'unsupported path: {p}')
        if p.is_file(): files[p.relative_to(root).as_posix()]=sha(p)
    if not files: raise ValueError('empty checkpoint')
    return files

def canonical(files): return json.dumps(files,sort_keys=True,separators=(',',':')).encode()

class Store:
    def __init__(self,root):
        self.root=Path(root).resolve(); self.root.mkdir(parents=True,exist_ok=True)
    def _path(self,key):
        if len(key)!=64 or any(c not in '0123456789abcdef' for c in key): raise ValueError('invalid checkpoint id')
        return self.root/key
    def capture(self,source):
        source=Path(source)
        if source.is_symlink(): raise ValueError('real source required')
        source=source.resolve()
        if self.root == source or self.root.is_relative_to(source) or source.is_relative_to(self.root): raise ValueError('store and input must be separate')
        files=inventory(source); key=hashlib.sha256(canonical(files)).hexdigest(); dest=self._path(key)
        if dest.exists(): self.verify(key); return key
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            staging=Path(tmp)/'snapshot'; staging.mkdir(); shutil.copytree(source,staging/'files',symlinks=True)
            if inventory(staging/'files')!=files: raise ValueError('source changed during capture')
            (staging/'manifest.json').write_bytes(canonical(files)); os.rename(staging,dest)
        return key
    def verify(self,key):
        p=self._path(key)
        if p.is_symlink() or (p/'manifest.json').is_symlink(): raise ValueError('invalid checkpoint paths')
        raw=(p/'manifest.json').read_bytes()
        if hashlib.sha256(raw).hexdigest()!=key: raise ValueError('manifest hash mismatch')
        expected=json.loads(raw)
        if inventory(p/'files')!=expected: raise ValueError('artifact hash mismatch')
        return expected
    def restore(self,key,destination):
        expected=self.verify(key); dest=Path(destination).absolute()
        if dest.exists() or dest.is_symlink(): raise FileExistsError(dest)
        if dest.resolve().is_relative_to(self.root):
            raise ValueError('restore must be outside the checkpoint store')
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            staging=Path(tmp)/'restored'; shutil.copytree(self._path(key)/'files',staging,symlinks=True)
            if inventory(staging)!=expected: raise ValueError('restore mismatch')
            if dest.exists() or dest.is_symlink(): raise FileExistsError(dest)
            os.rename(staging,dest)
