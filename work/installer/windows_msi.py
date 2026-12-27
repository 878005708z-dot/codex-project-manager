"""每用户安装。系统只管理随包文件、快捷方式与自己的注册项。"""
import ctypes,re
from package import m,schema,stage,package,cab,src,name,product,version,upgrade,guid

def db_init():
    dll=ctypes.WinDLL('msi')
    handle=ctypes.c_uint()
    def check(rc):
        if rc:raise OSError(rc,ctypes.FormatError(rc))
    # 在插入首条本地化字符串前给空库指定简体中文代码页。
    (stage/'charset.idt').write_bytes(b'\r\n\r\n936\t_ForceCodepage\r\n')
    check(dll.MsiOpenDatabaseW(str(package),ctypes.c_void_p(3),ctypes.byref(handle)))
    try:
        check(dll.MsiDatabaseImportW(handle,str(stage),'charset.idt'))
        check(dll.MsiDatabaseCommit(handle))
    finally:dll.MsiCloseHandle(handle)
    db=m.OpenDatabase(str(package),m.MSIDBOPEN_TRANSACT)
    for table in schema.tables:table.create(db)
    m.add_data(db,'_Validation',schema._Validation_records)
    si=db.GetSummaryInformation(20)
    for k,v in [(m.PID_CODEPAGE,936),(m.PID_TITLE,'Installation Database'),(m.PID_SUBJECT,'Codex Project Manager'),
                (m.PID_AUTHOR,'Codex Project Manager'),(m.PID_TEMPLATE,'x64;2052'),(m.PID_REVNUMBER,m.gen_uuid()),
                (m.PID_WORDCOUNT,10),(m.PID_PAGECOUNT,500),(m.PID_APPNAME,'Codex Project Manager Setup')]:
        si.SetProperty(k,v)
    si.Persist()
    return db

def short_name(long,n,is_dir=False):
    if re.fullmatch(r'[A-Za-z0-9_]{1,8}(\.[A-Za-z0-9_]{1,3})?',long):return long
    ext=long.rsplit('.',1)[-1] if not is_dir and '.' in long else ''
    return ('D' if is_dir else 'F')+('%05d'%n)+('.'+ext[:3] if ext and ext.isascii() else '')+'|'+long

def build(files):
    db=db_init()
    def add(table,rows):m.add_data(db,table,rows)
    add('Property',[
        ('ProductName',name),('ProductVersion',version),('ProductLanguage','2052'),
        ('ProductCode',product),('UpgradeCode',upgrade),('Manufacturer','Codex Project Manager'),
        ('INSTALLLEVEL','1'),('ARPPRODUCTICON','App.ico'),('ARPNOMODIFY','1'),('ARPNOREPAIR','1'),
        ('ARPCOMMENTS','本机项目、对话与成果管理。卸载保留个人资料库。'),
        ('SecureCustomProperties','OLDVERSION;NEWVERSION;INSTALLDIR;STARTDIR;DESKDIR')])
    add('LaunchCondition',[('VersionNT64','请在 64 位 Windows 电脑上运行。'),
                           ('NOT NEWVERSION OR Installed','电脑上已有相同或更高版本。')])
    add('Upgrade',[(upgrade,None,version,None,1,None,'OLDVERSION'),(upgrade,version,None,None,258,None,'NEWVERSION')])
    actions={'FindRelatedProducts':200,'LaunchConditions':300,'CostInitialize':800,'FileCost':900,
        'CostFinalize':1000,'InstallValidate':1400,'InstallInitialize':1500,'RemoveExistingProducts':1510,
        'ProcessComponents':1600,'UnpublishFeatures':1800,'RemoveShortcuts':3200,'RemoveRegistryValues':3300,
        'RemoveFiles':3500,'RemoveFolders':3600,'InstallFiles':4000,'CreateShortcuts':4500,
        'WriteRegistryValues':5000,'RegisterUser':6000,'RegisterProduct':6100,'PublishFeatures':6300,
        'PublishProduct':6400,'InstallFinalize':6600}
    add('InstallExecuteSequence',[(a,'OLDVERSION' if a=='RemoveExistingProducts' else None,n) for a,n in actions.items()])
    add('InstallUISequence',[(a,None,n) for a,n in actions.items() if n<=1000]+[('ExecuteAction',None,1300)])
    add('Feature',[('Core',None,name,None,1,1,'INSTALLDIR',0),
                   ('DesktopLink',None,'桌面快捷方式',None,2,2,None,0)])
    add('Icon',[('App.ico',m.Binary(str(src/'icon.ico')))])
    dirs=[('TARGETDIR',None,'SourceDir'),('LocalAppDataFolder','TARGETDIR','.'),
          ('AppPrograms','LocalAppDataFolder','Programs'),('INSTALLDIR','AppPrograms','CODEXLIB|CodexLibrary'),
          ('DesktopFolder','TARGETDIR','.'),('DESKDIR','DesktopFolder','.'),
          ('ProgramMenuFolder','TARGETDIR','.'),('STARTDIR','ProgramMenuFolder','.')]
    locations={'.':'INSTALLDIR'}
    comps=[];parts=[];entries=[]
    for n,(fileid,path,size) in enumerate(files,1):
        current='INSTALLDIR'
        for folder in reversed(path.parents):
            tag=folder.as_posix()
            if tag not in locations:
                k='D%04d'%len(locations)
                dirs.append((k,current,short_name(folder.name,len(locations),True)))
                locations[tag]=k
            current=locations[tag]
        if path.as_posix()==name+'.exe':launcher=fileid
        c='C'+fileid
        comps.append((c,guid('file:'+path.as_posix()),current,256,None,fileid))
        parts.append(('Core',c))
        entries.append((fileid,c,short_name(path.name,n),size,None,None,512,n))
    add('Directory',dirs)
    keys=[];links=[]
    for ident,folder,feature in [('Menu','STARTDIR','Core'),('Desk','DESKDIR','DesktopLink')]:
        reg='Reg'+ident
        comp='Link'+ident
        comps.append((comp,guid(comp),folder,260,None,reg))
        parts.append((feature,comp))
        keys.append((reg,1,r'Software\CodexLibrary\Setup',ident,version,comp))
        links.append(('Shortcut'+ident,folder,'CODEXLIB|'+name,comp,'[#'+launcher+']',None,
                      '打开本机的 Codex 项目、对话和成果',None,'App.ico',0,1,'INSTALLDIR'))
    keys.append(('InstalledAt',1,r'Software\CodexLibrary\Setup','Path','[INSTALLDIR]','LinkMenu'))
    add('Component',comps)
    add('FeatureComponents',parts)
    add('Registry',keys)
    add('Shortcut',links)
    add('File',entries)
    add('Media',[(1,len(entries),None,'#content.cab',None,None)])
    m.add_stream(db,'content.cab',str(cab))
    db.Commit()
    db.Close()
    db=m.OpenDatabase(str(package),m.MSIDBOPEN_READONLY)
    v=db.OpenView('SELECT `FileName` FROM `File` ORDER BY `Sequence`')
    v.Execute(None)
    for k,p,size in files:
        val=v.Fetch().GetString(1)
        assert val.split('|')[-1]==p.name,(val,p)
    v.Close()
    db.Close()
    print('MSI',len(entries),'files',package.stat().st_size,flush=True)
