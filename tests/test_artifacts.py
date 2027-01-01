import pytest
from siliconguard.artifacts import Store

def test_roundtrip(tmp_path):
    source=tmp_path/'input';source.mkdir();(source/'db.odb').write_text('fixture');(source/'nested').mkdir();(source/'nested'/'constraints.sdc').write_text('fixture sdc')
    store=Store(tmp_path/'store');key=store.capture(source);assert store.capture(source)==key
    dest=tmp_path/'restored';store.restore(key,dest);assert (dest/'db.odb').read_text()=='fixture';assert (dest/'nested'/'constraints.sdc').read_text()=='fixture sdc'
    (dest/'db.odb').write_text('candidate');assert (source/'db.odb').read_text()=='fixture';assert store.verify(key)
    with pytest.raises(FileExistsError):store.restore(key,dest)

def test_corruption(tmp_path):
    source=tmp_path/'input';source.mkdir();(source/'a').write_text('fixture');store=Store(tmp_path/'store');key=store.capture(source);(store.root/key/'files'/'a').write_text('corrupted');dest=tmp_path/'restored'
    with pytest.raises(ValueError,match='hash mismatch'):store.restore(key,dest)
    assert not dest.exists()

def test_traversal(tmp_path):
    with pytest.raises(ValueError):Store(tmp_path/'store').verify('../outside')

def test_symlink(tmp_path):
    src=tmp_path/'src';src.mkdir();(src/'bad').symlink_to(tmp_path/'secret')
    with pytest.raises(ValueError):Store(tmp_path/'store').capture(src)

def test_root_symlink(tmp_path):
    src=tmp_path/'src';src.mkdir();(src/'a').write_text('x')
    link=tmp_path/'link';link.symlink_to(src,target_is_directory=True)
    with pytest.raises(ValueError):Store(tmp_path/'store').capture(link)

def test_restore_cannot_write_inside_verified_tree(tmp_path):
    src = tmp_path / "baseline"
    src.mkdir()
    (src / "db").write_text("synthetic")
    store = Store(tmp_path / "store")
    key = store.capture(src)
    alias = tmp_path / "alias"
    alias.symlink_to(store.root, target_is_directory=True)
    with pytest.raises(ValueError, match="outside"):
        store.restore(key, alias / key / "files" / "unexpected")
    assert list(store.verify(key)) == ["db"]
