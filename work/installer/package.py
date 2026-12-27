"""用本机 Windows SDK 组件打包每用户安装程序。安装载荷只来自核对过的便携包。"""
import hashlib, os, subprocess, sys, tempfile, uuid, warnings, zipfile
from pathlib import Path, PurePosixPath
warnings.filterwarnings('ignore',category=DeprecationWarning)
import msilib as m
from msilib import schema,sequence
base=Path(__file__).resolve().parent
out=base.parents[1]/'outputs'
src=base.parent/'src'
stage=base/'build'
stage.mkdir(exist_ok=True)
name='Codex 项目管理器'
version='2.3.0'
upgrade='{E415AACC-9A72-4DB8-A54C-69CC57030CFD}'
product='{743839CC-EDB8-4620-95F0-61B3817A8B8F}'
win=Path(os.environ['WINDIR'])
source=out/(name+' - Windows x64.zip')
package=stage/'CodexLibrary.msi'
cab=stage/'payload.cab'
def guid(key):
    return '{'+str(uuid.uuid5(uuid.UUID(upgrade),key)).upper()+'}'

def cabinet():
    # 只解出安装文件，绝不从 outputs 或当前用户资料库扫描收集文件。
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    marker=stage/'payload.version'
    reuse=cab.exists() and marker.exists() and marker.read_text()==digest
    files=[]
    with zipfile.ZipFile(source) as z,tempfile.TemporaryDirectory(dir=stage) as temp:
        folder=Path(temp)
        assert folder.resolve().parent==stage.resolve()
        for i,info in enumerate(sorted(z.infolist(),key=lambda r:r.filename),1):
            full=PurePosixPath(info.filename)
            assert full.parts[0]==name and not info.is_dir()
            path=full.relative_to(name)
            assert '..' not in path.parts and not any('\\' in p or ':' in p for p in path.parts)
            assert path.as_posix() in [name+'.exe','使用说明.md'] or path.parts[0]=='程序'
            assert not {'资料库','指纹网站','界面预览','设计方案','__pycache__'}.intersection(path.parts)
            assert path.suffix.lower() not in {'.log','.jsonl','.sqlite','.bak','.db','.lnk','.url','.pem'}
            fileid='F%05d'%i
            files.append((fileid,path,info.file_size))
            if not reuse:
                data=z.read(info)
                assert data==(out/path).read_bytes(),str(path)
                if path.parts[0]=='程序' and path.parts[1]!='runtime':
                    assert data==(src/PurePosixPath(*path.parts[1:])).read_bytes()
                (folder/fileid).write_bytes(data)
        assert len(set(p.as_posix().casefold() for _,p,_ in files))==len(files)
        assert any(p.as_posix()=='程序/runtime/pythonw.exe' for _,p,_ in files)
        if reuse:return files
        lines=['.OPTION EXPLICIT','.Set CabinetNameTemplate=payload.cab','.Set DiskDirectoryTemplate=.',
            '.Set Cabinet=ON','.Set Compress=ON','.Set CompressionType=LZX','.Set CompressionMemory=18',
            '.Set MaxDiskSize=0','.Set MaxCabinetSize=0','.Set MaxErrors=1']
        lines.extend(f'{k} {k}' for k,p,n in files)
        (folder/'build.ddf').write_text('\n'.join(lines)+'\n',encoding='ascii')
        r=subprocess.run([str(win/'System32/makecab.exe'),'/V1','/F','build.ddf'],cwd=folder,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        if r.returncode or not (folder/'payload.cab').exists():
            raise ValueError(r.stdout.decode('mbcs','replace')[-1250:])
        (folder/'payload.cab').replace(cab)
        marker.write_text(digest)
    return files

def compile_setup():
    target=out/(name+' '+version+' 安装包.exe')
    csc=win/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(csc),'/nologo','/target:winexe','/platform:x64','/optimize+','/codepage:65001',
        '/out:'+str(target),'/win32icon:'+str(src/'icon.ico'),'/win32manifest:'+str(base/'Setup.manifest'),
        '/resource:'+str(src/'icon.ico')+',Logo.ico','/resource:'+str(package)+',CodexLibrary.msi',
        '/reference:System.Windows.Forms.dll','/reference:System.Drawing.dll',str(base/'Setup.cs')],
        cwd=base,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    print('EXE',target.name,target.stat().st_size,flush=True)
if __name__=='__main__':
    if 'exe' in sys.argv:
        compile_setup()
        sys.exit()
    files=cabinet()
    print('CAB',len(files),'files,',sum(f[2] for f in files),'bytes ->',cab.stat().st_size,flush=True)
    if 'cab' not in sys.argv:
        from windows_msi import build
        build(files)
        if 'msi' not in sys.argv:compile_setup()
