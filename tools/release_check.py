"""Conservative local publication check; never uploads or modifies files."""
import argparse
from pathlib import Path
import re
import subprocess
import zipfile
import tarfile
import stat

FORBIDDEN_PARTS={'data','logs','exports','reports','runtime','.venv','inventory','fixtures','.git'}
FORBIDDEN_SUFFIXES={'.cu8','.iq','.wav','.mp3','.sqlite','.db','.duckdb','.parquet','.csv','.log','.sigmf-data','.sigmf-meta','.npz','.json','.bundle','.exe','.dll','.pyd','.so','.pkl','.pickle','.pt','.pth','.onnx','.pem','.key'}
MARKERS=[r'C:\\Users\\',r'C:\\SDRTools\\',r'C:\\RTLSDRBlog\\',r'00000001',r'451[._]300',r'ghp_[A-Za-z0-9]{20,}',r'sk-[A-Za-z0-9]{20,}']


def violations(name,content):
    path=Path(name);result=[]
    if set(path.parts)&FORBIDDEN_PARTS or path.suffix.lower() in FORBIDDEN_SUFFIXES or '.duckdb.' in path.name.lower() or name.endswith('config.local.toml'):
        result.append(f'{name}: private/runtime path')
    text=content.decode('utf8',errors='replace')
    for pattern in MARKERS:
        if re.search(pattern,text): result.append(f'{name}: private identifier/path or credential pattern')
    return result


def archive_findings(path):
    """Inspect bounded artifact members without extracting them."""
    errors=[];count=0;total=0;names=[]
    def check(name,data):
        nonlocal count,total
        count+=1;total+=len(data);names.append(name)
        if count>5000 or total>128*1024*1024:raise ValueError('Archive exceeds publication budget')
        normalized=name.replace('\\','/')
        if normalized.startswith('/') or ':' in normalized or '..' in Path(normalized).parts:errors.append(name+': unsafe archive path')
        detector=Path(__file__).read_bytes().replace(b'\r\n',b'\n')
        detector_match=normalized.endswith('tools/release_check.py') and data.replace(b'\r\n',b'\n')==detector
        errors.extend(violations(normalized,b'' if detector_match else data))
    if str(path).endswith('.tar.gz'):
        with tarfile.open(path) as archive:
            for item in archive:
                if item.issym() or item.islnk() or not (item.isfile() or item.isdir()):errors.append(item.name+': archive link or special member')
                if item.isfile():
                    if item.size>16*1024*1024:raise ValueError('Oversized archive member')
                    check(item.name,archive.extractfile(item).read(16*1024*1024+1))
    else:
        with zipfile.ZipFile(path) as archive:
            for item in archive.infolist():
                if item.is_dir():continue
                if stat.S_ISLNK(item.external_attr>>16):errors.append(item.filename+': archive link')
                if item.file_size>16*1024*1024:raise ValueError('Oversized archive member')
                check(item.filename,archive.read(item))
    for notice in ('LICENSE','THIRD_PARTY_NOTICES.md'):
        if not any(n.split('/')[-1]==notice for n in names):errors.append('Missing artifact notice: '+notice)
    return count,errors


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--tracked',action='store_true');parser.add_argument('--wheel',type=Path);parser.add_argument('--archive',type=Path);args=parser.parse_args()
    root=Path(__file__).resolve().parents[1];errors=[];count=0
    if args.wheel or args.archive:
        count,errors=archive_findings(args.wheel or args.archive)
    else:
        names=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode().split('\0')
        for name in filter(None,names):
            count+=1
            if name=='tools/release_check.py':continue  # detector patterns themselves
            content=subprocess.check_output(['git','show',':'+name],cwd=root)
            errors+=violations(name,content)
    for error in errors:print(error)
    print(f'Checked {count} files; {len(errors)} publication findings. Manual review is still required.')
    return bool(errors)


if __name__=='__main__':raise SystemExit(main())
