"""Small file operations confined to user folders. No overwrites."""
import hashlib
from pathlib import Path
import shutil
import stat

ROOTS=("Desktop","Documents","Downloads")

def resolve(name):
    if not name or any(c in name for c in ':\\<>|"*?') or not name.isprintable():
        raise ValueError()
    parts=name.split("/")
    if parts[0] not in ROOTS or any(p in ("",".","..") or p.endswith((" ",".")) for p in parts):
        raise ValueError()
    path=Path.home()
    for part in parts:
        path=path/part
        if path.is_symlink() or path.is_reserved():
            raise ValueError()
        if path.exists() and getattr(path.lstat(),"st_file_attributes",0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError()
    if not path.parent.is_dir():
        raise ValueError()
    return path

def fingerprint(path):
    info=path.stat()
    if not path.is_file() or info.st_size>32*1024*1024:
        raise ValueError()
    with path.open("rb") as f:
        return (info.st_dev,info.st_ino,info.st_mtime_ns,hashlib.file_digest(f,"sha256").hexdigest())

def inspect(source,dest):
    src,dst=resolve(source),resolve(dest)
    if dst.exists() or src.suffix.lower()!=dst.suffix.lower() or src.suffix.lower() not in {
        ".txt",".md",".csv",".pdf",".jpg",".jpeg",".png",".json",".docx",".xlsx",".pptx"}:
        raise ValueError()
    return fingerprint(src)

def apply(action,source,dest,expected):
    src,dst=resolve(source),resolve(dest)
    if action=="undo copy":
        if fingerprint(dst)!=expected:
            raise ValueError()
        dst.unlink()
        return
    if inspect(source,dest)!=expected:
        raise ValueError()
    if action=="copy":
        with src.open("rb") as f,dst.open("xb") as out:
            shutil.copyfileobj(f,out)
    else:
        src.rename(dst)  # Windows refuses existing destinations
    return fingerprint(dst)
