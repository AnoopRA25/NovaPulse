import platform, os, time, threading
from pathlib import Path
import psutil as ps


def processor():
    if os.name == 'nt':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
                return winreg.QueryValueEx(key, 'ProcessorNameString')[0].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


class Monitor:
    def __init__(self):
        self.name = processor()
        self.drive = os.getenv('SystemDrive', '') + os.sep
        self._lock = threading.Lock()
        self.last = None
        self.prev = []
        self.physical = ps.cpu_count(logical=False)

    def read(self):
        with self._lock:
            cpu = ps.cpu_times()
            total = cpu.user + cpu.system + cpu.idle
            net = ps.net_io_counters()
            now = time.monotonic()
            ram = ps.virtual_memory()
            disk = ps.disk_usage(self.drive)
            try:
                battery = ps.sensors_battery()
            except (OSError, ps.Error):
                battery = None
            result = dict(name=self.name, device=platform.node(), system=platform.system()+' '+platform.release(),
                          cores=ps.cpu_count(), drive=self.drive, uptime=int(time.time()-ps.boot_time()),
                          battery=None if not battery else [round(battery.percent), battery.power_plugged],
                          ram=ram.percent, used=(ram.total-ram.available)/2**30, memory=ram.total/2**30,
                          disk=disk.percent, free=disk.free/2**30, capacity=disk.total/2**30)
            threads = ps.cpu_times(percpu=True)
            loads = []
            for a,b in zip(self.prev,threads):
                busy = b.user-a.user+b.system-a.system
                loads.append(round(100*max(0,busy)/max(.001,busy+max(0,b.idle-a.idle))))
            self.prev = threads
            result.update(extra=extra,loads=loads,physical=self.physical,
                          remaining=battery.secsleft if battery else None)
            if self.last:
                stamp, ticks, idle, recv, sent = self.last
                factor = 8e-6/max(.001, now-stamp)
                usage = 100*(1-(cpu.idle-idle)/(total-ticks)) if total>ticks else 0
                result.update(cpu=min(100,max(0,usage)), down=max(0,net.bytes_recv-recv)*factor,
                              up=max(0,net.bytes_sent-sent)*factor)
            self.last = now,total,cpu.idle,net.bytes_recv,net.bytes_sent
            return result


import secrets, json, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import subprocess
extra = {'loading': os.name=='nt'}

def sensors():
    global extra
    shell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    script = Path(__file__).with_name('sensors.ps1').read_text()
    try:
        with subprocess.Popen([str(shell), '-NoProfile','-NonInteractive','-Command',script],
                              creationflags=0x08000000,stdout=subprocess.PIPE, encoding='utf8', errors='replace') as proc:
            for line in proc.stdout:
                try:
                    extra = {**extra, **json.loads(line), 'loading':False}
                except (ValueError,TypeError):
                    continue
    except OSError:
        pass
    finally:
        extra = {**extra,'loading':False,'load':None,'temps':[]}

if os.name=='nt':
    threading.Thread(target=sensors,daemon=True).start()

monitor = Monitor()
route = '/' + secrets.token_hex(24) + '/'
page = Path(__file__).with_name('ui.html').read_bytes().replace(b'/*QRLIB*/',Path(__file__).with_name('qr.js').read_bytes()+b'\n;'+Path(__file__).with_name('fflate.js').read_bytes())

import heapq, stat
roots = {k:Path.home()/k for k in ['Downloads','Documents','Desktop','Pictures','Videos','Music']}
roots['Temp']=Path.home()/'AppData'/'Local'/'Temp'
records={}
scanlock=threading.Lock()

def plain(p):
    s=p.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&1024:
        raise ValueError
    return s

def scan(clean):
    with scanlock:
        items=[]
        groups={}
        skipped=count=0
        for key,root in roots.items():
            if clean and key!='Temp':continue
            stack=[root]
            groups[key]=0
            while stack:
                folder=stack.pop()
                try:
                    if not stat.S_ISDIR(plain(folder).st_mode):continue
                    with os.scandir(folder) as entries:
                        for ent in entries:
                            p=Path(ent.path)
                            try:s=plain(p)
                            except (ValueError,OSError):
                                skipped+=1
                                continue
                            if stat.S_ISDIR(s.st_mode):
                                stack.append(p)
                            elif stat.S_ISREG(s.st_mode) and s.st_size:
                                if clean and (s.st_mtime>time.time()-604800 or p.suffix.lower() not in ('.tmp','.temp','.log','.old','.dmp')):continue
                                count+=1
                                groups[key]+=s.st_size
                                heapq.heappush(items,(s.st_size,str(p),s.st_mtime_ns,key))
                                if len(items)>100:heapq.heappop(items)
                except (ValueError,OSError):
                    skipped+=1
        rows=[]
        current={}
        for size,path,stamp,key in sorted(items,reverse=True):
            token=secrets.token_hex(12)
            current[token]=(Path(path),key,size,stamp)
            rows.append([token,path,size])
        records[clean]=current
        return dict(rows=rows,groups=groups,count=count,skipped=skipped)

def apps():
    import winreg as w
    found=set()
    for hive in (w.HKEY_CURRENT_USER,w.HKEY_LOCAL_MACHINE):
        for flag in (w.KEY_WOW64_64KEY,w.KEY_WOW64_32KEY):
            try:
                with w.OpenKey(hive,r'Software\Microsoft\Windows\CurrentVersion\Uninstall',0,w.KEY_READ|flag) as parent:
                    for i in range(w.QueryInfoKey(parent)[0]):
                        try:
                            with w.OpenKey(parent,w.EnumKey(parent,i)) as k:
                                def field(name):
                                    try:return w.QueryValueEx(k,name)[0]
                                    except OSError:return ''
                                name=field('DisplayName')
                                if name and not field('SystemComponent'):
                                    found.add((str(name),str(field('Publisher')),str(field('DisplayVersion')),int(field('EstimatedSize') or 0)*1024))
                        except (OSError,ValueError,TypeError):pass
            except OSError:pass
    return sorted(found,key=lambda a:a[0].lower())

def utility(action):
    if action=='backup-local':
        import zipfile
        dest=home/('NovaPulse-Backup-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.zip')
        with gaming_lock,actlock,zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as z:
            for item in home.iterdir():
                if item.is_file() and not item.is_symlink() and re.fullmatch(r'(preferences\.json|automations\.json|games\.json|health\.json|activity\.sqlite|[0-9a-f]{32}\.csv|art-[0-9a-f]{1,32}\.jpg)',item.name):
                    z.write(item,item.name)
        return dest.name
    if action.startswith('race-'):return telemetry(action[5:])
    if action=='security' and os.name=='nt':
        shell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        script='''$ErrorActionPreference='SilentlyContinue'
$d=Get-MpComputerStatus
$f=@(Get-NetFirewallProfile | Where-Object Enabled -eq 'True' | ForEach-Object {$_.Name})
@{antivirus=$d.AntivirusEnabled;realtime=$d.RealTimeProtectionEnabled;age=$d.AntivirusSignatureAge;firewall=$f} | ConvertTo-Json -Compress'''
        return json.loads(subprocess.check_output([str(shell),'-NoProfile','-NonInteractive','-Command',script],timeout=15,creationflags=hidden))
    links={'privacy':'privacy','camera':'privacy-webcam','mic':'privacy-microphone','update':'windowsupdate','backup':'backup','display':'display','clipboard':'clipboard','wifi':'network-wifi','usage':'datausage','focus':'quiethours','rgb':'personalization-lighting','securityapp':'windowsdefender'}
    if action in links:
        os.startfile('ms-settings:'+links[action]);return True
    if action=='health':return batterylog()
    if action.startswith('plan-') and os.name=='nt':return powerplan(action[5:])
    if action=='tasks':return processes()
    if action.startswith('close-') and os.name=='nt':
        _,pid,stamp=action.split('-')
        proc=ps.Process(int(pid))
        if int(proc.create_time())!=int(stamp) or proc.username()!=ps.Process().username() or proc.name().lower() in ('novapulse.exe','explorer.exe','msedgewebview2.exe'):raise ValueError
        return close_window(proc.pid)
    if action=='startup' and os.name=='nt':
        os.startfile('ms-settings:startupapps')
        return True
    if action in ('storage','cleanup'):return scan(action=='cleanup')
    if os.name!='nt':raise ValueError
    if action=='apps':return apps()
    if action=='settings':
        os.startfile('ms-settings:appsfeatures')
        return True
    for batch in records.values():
        if action in batch:
            p,key,size,stamp=batch[action]
            root=roots[key]
            folder=p.parent
            while folder!=root:
                plain(folder)
                folder=folder.parent
            plain(root)
            s=plain(p)
            if s.st_size!=size or s.st_mtime_ns!=stamp:raise ValueError
            subprocess.Popen([str(Path(os.environ['SystemRoot'])/'explorer.exe'),'/select,',str(p)])
            return True
    raise ValueError

import csv,re,uuid,datetime
home=Path(__file__).resolve().parent
store=home/'games.json'
try:
    library=json.loads(store.read_text(encoding='utf8'))
    library['history']=[v for v in library['history'] if re.fullmatch('[0-9a-f]{32}',v['id'])]
    library['games']={k:v for k,v in library['games'].items() if re.fullmatch('[0-9a-f]{1,32}',k)}
except FileNotFoundError:
    library={'games':{},'history':[]}
gaming_lock=threading.Lock()
session=None
plans={'Balanced':2,'Detailed':1,'Battery saver':5}

def save_games():
    tmp=store.with_suffix('.tmp')
    tmp.write_text(json.dumps(library),encoding='utf8')
    tmp.replace(store)

def steam_games():
    if os.name!='nt':return {}
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as k:
            base=Path(winreg.QueryValueEx(k,'SteamPath')[0])
    except OSError:return {}
    dirs={base}
    try:
        cfg=(base/'steamapps/libraryfolders.vdf').read_text(encoding='utf8',errors='replace')
        dirs.update(Path(x.replace(chr(92)*2,chr(92))) for x in re.findall(r'"path"\s+"([^"]+)"',cfg))
    except OSError:pass
    games={}
    for folder in dirs:
        for file in (folder/'steamapps').glob('appmanifest_*.acf'):
            try:
                m=re.search(r'"name"\s+"([^"]+)"',file.read_text(encoding='utf8',errors='replace'))
                app=file.stem.split('_')[-1]
                if m and app.isdigit() and app!='228980':games[app]=m[1][:90]
            except OSError:continue
    return games

from collections import Counter,deque
import ctypes,sys,math
hidden=0x08000000 if os.name=='nt' else 0
class Frames:
    def __init__(self,target):
        self.proc=None
        self.lock=threading.Lock()
        self.target=target
        self.status='Waiting for a foreground game' 
        self.chain=None
        self.hist=Counter()
        self.recent=deque(maxlen=120)
        self.last=0
        self.label='Nova'+uuid.uuid4().hex
        self.closed=False

    def start(self):
        if os.name!='nt':
            self.status='PresentMon requires Windows'
            return
        try:
            args=[str(home/'PresentMon.exe'),'--output_stdout','--v1_metrics','--no_console_stats','--session_name',self.label]
            if self.target:args+=['--process_id',str(self.target)]
            self.proc=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=hidden,text=True,errors='replace')
            threading.Thread(target=self.stream,daemon=True).start()
        except OSError:self.status='Cannot launch PresentMon. Check the extracted files.'

    def stream(self):
        user=ctypes.WinDLL('user32')
        user.GetForegroundWindow.restype=ctypes.c_void_p
        user.GetWindowThreadProcessId.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ulong)]
        fg=ctypes.c_ulong()
        pending=Counter()
        check=0
        index=9
        for row in csv.reader(self.proc.stdout):
            if self.closed:return
            if row and row[0].strip().lower()=='application':
                labels=[x.strip().lower() for x in row]
                if 'msbetweenpresents' in labels:index=labels.index('msbetweenpresents')
                continue
            if len(row)<=max(index,2) or not row[1].isdigit():continue
            name,pid,swap=row[:3]
            if self.target and int(pid)!=self.target:continue
            if self.chain and self.chain!=(pid,swap):continue
            if not self.target and not self.chain:
                if time.monotonic()>check:
                    user.GetWindowThreadProcessId(user.GetForegroundWindow(),ctypes.byref(fg))
                    check=time.monotonic()+.2
                if int(pid)!=fg.value or name.lower() in ('novapulse.exe','msedgewebview2.exe','explorer.exe','chrome.exe','msedge.exe','firefox.exe','dwm.exe','steam.exe','steamwebhelper.exe','applicationframehost.exe','windowsterminal.exe','conhost.exe','taskmgr.exe','unknown','<unknown>'):continue
            try:v=float(row[index])
            except ValueError:continue
            if not .01<=v<=60000:continue
            if self.chain is None:
                pending[pid,swap]+=1
                if pending[pid,swap]<12:continue
                self.chain=(pid,swap)
                self.status=name+' · PID '+pid
            if self.chain==(pid,swap):self.push(v)
        if not self.closed:self.status='Capture ended. Check Windows Performance Log Users permissions or restart the session.'

    def push(self,v):
        with self.lock:
            self.last=time.monotonic()
            self.hist[round(v,2)]+=1
            self.recent.append(v)

    def info(self,final=False):
        with self.lock:
            vals=list(self.recent)
            hist=self.hist.copy() if final else None
        live=vals and time.monotonic()-self.last<3
        msg=self.status
        if vals and not live:msg+=' · No recent frames'
        elif not vals and not self.chain and self.proc and self.proc.poll() is None:msg='Waiting for frames. Focus the game or choose its process before recording.'
        out=dict(status=msg,fps=round(1000*len(vals)/sum(vals),1) if live else None,trace=vals)
        if hist:
            n=sum(hist.values())
            def low(div):
                if n<div:return None
                left=count=math.ceil(n/div)
                total=0
                for v in sorted(hist,reverse=True):
                    take=min(left,hist[v]);total+=take*v;left-=take
                    if left==0:break
                return round(1000*count/total,1)
            out.update(frames=n,mean=round(1000*n/sum(v*c for v,c in hist.items()),1),minimum=round(1000/max(hist),1),maximum=round(1000/min(hist),1),low=low(100),rare=low(1000),slow=sum(c for v,c in hist.items() if v>50))
        return out

    def close(self):
        self.closed=True
        if self.proc and self.proc.poll() is None:
            try:
                subprocess.run([str(home/'PresentMon.exe'),'--session_name',self.label,'--terminate_existing_session'],creationflags=hidden,timeout=2,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                self.proc.wait(timeout=1)
            except (OSError,subprocess.TimeoutExpired):self.proc.terminate()

previous={}
def processes():
    global previous
    result=[];current={};now=time.monotonic()
    for p in ps.process_iter(['name','memory_info','cpu_times','create_time']):
        try:
            i=p.info
            if not p.pid or not i['name'] or not i['memory_info'] or not i['cpu_times']:continue
            used=i['cpu_times'].user+i['cpu_times'].system
            k=(p.pid,i['create_time'])
            old,t=previous.get(k,(used,now))
            current[k]=(used,now)
            result.append([p.pid,i['name'],round(i['memory_info'].rss/1048576,1),round(max(0,used-old)*100/max(.01,now-t)/(ps.cpu_count() or 1),1),int(i['create_time'] or 0)])
        except (ps.Error,OSError):pass
    previous=current
    return sorted(result,key=lambda r:-r[2])

def close_window(pid):
    import ctypes.wintypes as wt
    user=ctypes.WinDLL('user32')
    user.PostMessageW.argtypes=[wt.HWND,wt.UINT,wt.WPARAM,wt.LPARAM]
    user.IsWindowVisible.argtypes=[wt.HWND]
    user.GetWindowThreadProcessId.argtypes=[wt.HWND,ctypes.POINTER(wt.DWORD)]
    sent=[]
    @ctypes.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
    def visit(hwnd,_):
        owner=wt.DWORD()
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
        if owner.value==pid and user.IsWindowVisible(hwnd):
            sent.append(user.PostMessageW(hwnd,16,0,0))
            return False
        return True
    user.EnumWindows(visit,0)
    if not any(sent):raise ValueError
    return True

def memory_leaders():
    items=[]
    for proc in ps.process_iter(['name','memory_info']):
        i=proc.info
        if i['memory_info'] and i['name']:
            items.append([round(i['memory_info'].rss/1048576),i['name']])
    return sorted(items,reverse=True)[:5]

def record(run):
    sampler=Monitor()
    sampler.read()
    while not run['stop'].wait(run['interval']):
        try:
            d=sampler.read()
            row=[int(time.time()-run['start']),round(d['cpu'],1),d['ram'],d['extra'].get('load'),run['capture'].info()['fps']]
            with gaming_lock:
                if session is not run:return
                with (home/(run['id']+'.csv')).open('a',newline='') as f:csv.writer(f).writerow(row)
                if row[2]>run.get('peakRam',0):
                    run['peakRam']=row[2]
                    run['leaders']=memory_leaders()
                run['last']=row
                run['n']+=1
                for i,value in enumerate(row[1:]):
                    if value is not None:
                        run['sum'][i]+=value
                        run['counts'][i]+=1
        except (OSError,ps.Error):run['error']='Sample failed. Check folder permissions.'

def average(run):
    values=[round(a/b,1) if b else None for a,b in zip(run['sum'],run['counts'])]
    values[3]=run['capture'].info(True).get('mean')
    return values

def gaming(q):
    global session
    op=q.get('op')
    with gaming_lock:
        games=library['games']
        key=q.get('key','')
        if op=='add':
            name=q.get('name','').strip()[:80]
            if not name:raise ValueError
            games[uuid.uuid4().hex]=name
            save_games()
        elif op=='steam':
            found=steam_games()
            games.update(found)
            save_games()
            return len(found)
        elif op=='launch' and key in games and key.isdigit():
            os.startfile('steam://rungameid/'+key)
        elif op=='remove' and key in games and not session:
            del games[key]
            save_games()
        elif op=='start' and key in games and not session:
            profile=q['profile']
            uid=uuid.uuid4().hex
            interval=plans[profile]
            with (home/(uid+'.csv')).open('x') as f:f.write('Seconds,CPU_percent,RAM_percent,GPU_percent,Presented_FPS\n')
            target=int(q.get('pid') or 0)
            if target<0 or target>4294967295:raise ValueError
            cap=Frames(target)
            cap.start()
            session=dict(auto=target if q.get('auto') else None,capture=cap,id=uid,name=games[key],profile=profile,start=time.time(),interval=interval,stop=threading.Event(),n=0,sum=[0]*4,counts=[0]*4,last=[0,None,None,None,None])
            threading.Thread(target=record,args=(session,),daemon=True).start()
        elif op=='stop' and session:
            if q.get('only') and q['only']!=session['id']:return
            session['stop'].set()
            session['capture'].close()
            report=session['capture'].info(True)
            library['history'].insert(0,dict(report=report,peakRam=session.get('peakRam'),leaders=session.get('leaders',[]),id=session['id'],name=session['name'],start=session['start'],duration=int(time.time()-session['start']),avg=average(session),n=session['n'],profile=session['profile']))
            session=None
            save_games()
        elif op in ('power','mode'):
            os.startfile('ms-settings:powersleep' if op=='power' else 'ms-settings:gaming-gamemode')
        elif op!='state':raise ValueError
        active=None if not session else {k:session.get(k) for k in ['name','start','profile','n','last','error']}
        if active:
            active['frames']=session['capture'].info()
            active['last']=active['last'][:4]+[active['frames']['fps']]
        return dict(games=games,covers=[k for k in games if (home/('art-'+k+'.jpg')).is_file()],history=library['history'][:50],active=active)

prefs=home/'preferences.json'
def preferences():
    try:return json.loads(prefs.read_text())
    except (OSError,ValueError):return dict(accent='#ad95ff',limit=80,hot=90,motion=True)
def options(q):
    if q.get('save'):
        if not re.fullmatch('#[0-9a-fA-F]{6}',q['accent']):raise ValueError
        cfg=dict(accent=q['accent'],limit=min(100,max(50,int(q['limit']))),hot=min(110,max(55,int(q['hot']))),motion=bool(q['motion']))
        prefs.write_text(json.dumps(cfg))
    return preferences()

def powerplan(key):
    exe=str(Path(os.environ['SystemRoot'])/'System32/powercfg.exe')
    def command(*args):
        return subprocess.check_output([exe,*args],creationflags=hidden,timeout=6).decode('mbcs',errors='replace')
    listing=command('/list')
    ids=re.findall(r'([0-9a-fA-F-]{36})\s+\((.*?)\)',listing)
    if key!='list':
        if key not in dict(ids):raise ValueError
        command('/setactive',key)
    return dict(available=ids,active=command('/getactivescheme').strip())

def batterylog():
    if os.name!='nt':return []
    p=home/'health.json'
    try:log=json.loads(p.read_text())
    except (OSError,ValueError):log=[]
    packs=extra.get('packs') or []
    if packs and all(0<(x.get('design') or 0)<4294967295 and 0<(x.get('full') or 0)<4294967295 for x in packs):
        day=datetime.date.today().isoformat()
        val=round(100*sum(x['full'] for x in packs)/sum(x['design'] for x in packs),1)
        if not log or log[-1][0]!=day:
            log.append([day,val])
            try:p.write_text(json.dumps(log))
            except OSError:pass
    return log

import sqlite3,socket,struct
from contextlib import closing
dbpath=home/'activity.sqlite'
actlock=threading.RLock()
settings={'enabled':False,'media':False,'breakMin':45,'name':'Player','budget':0,'price':0,'watts':0,'rules':True}
if dbpath.exists():
    with closing(sqlite3.connect(dbpath)) as db:
        try:settings.update(json.loads(db.execute('SELECT payload FROM options').fetchone()[0]))
        except (sqlite3.Error,TypeError,ValueError):pass
current_media={}
media_proc=None
media_at=0
act_error=''
continuous=0
last_alert=''
last_notice=0
def connect():
    db=sqlite3.connect(dbpath)
    db.executescript('''CREATE TABLE IF NOT EXISTS options(payload TEXT);
        CREATE TABLE IF NOT EXISTS playback(day TEXT,started REAL,ended REAL,title TEXT,seconds REAL);
        CREATE TABLE IF NOT EXISTS events(day TEXT,hour INTEGER,kind TEXT,label TEXT,amount REAL,PRIMARY KEY(day,hour,kind,label));''')
    return db

def metadata(proc):
    global current_media,media_at
    for raw in proc.stdout:
        if proc is not media_proc:return
        try:
            obj=json.loads(raw)
            if isinstance(obj,dict):
                current_media=obj
                media_at=time.monotonic()
        except ValueError:pass

def sync_media():
    global media_proc,current_media,media_at
    if not settings['enabled'] or not settings['media']:
        if media_proc and media_proc.poll() is None:media_proc.terminate()
        media_proc=None;current_media={};media_at=0
    elif os.name=='nt' and media_proc is None:
        shell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        media_proc=subprocess.Popen([str(shell),'-NoProfile','-NonInteractive','-Command',(home/'media.ps1').read_text()],creationflags=hidden,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,encoding='utf8',errors='replace')
        threading.Thread(target=metadata,args=(media_proc,),daemon=True).start()

def foreground():
    if os.name!='nt':return '',False
    import ctypes.wintypes as wt
    u=ctypes.WinDLL('user32')
    class Last(ctypes.Structure):
        _fields_=[('size',wt.UINT),('when',wt.DWORD)]
    info=Last(ctypes.sizeof(Last),0)
    if not u.GetLastInputInfo(ctypes.byref(info)):return '',False
    u.GetForegroundWindow.restype=wt.HWND
    u.GetWindowThreadProcessId.argtypes=[wt.HWND,ctypes.POINTER(wt.DWORD)]
    win=u.GetForegroundWindow()
    if not win:return '',False
    pid=wt.DWORD()
    u.GetWindowThreadProcessId(win,ctypes.byref(pid))
    if not pid.value:return '',False
    try:name=ps.Process(pid.value).name()
    except ps.Error:return '',False
    if name.lower() in ('lockapp.exe','logonui.exe','winlogon.exe'):return '',False
    return name,((ctypes.windll.kernel32.GetTickCount()-info.when)&0xffffffff)<120000

def accumulate(db,stamp,elapsed,app,active,media,changes):
    rows=[('tracked','all',elapsed)]
    playing=media.get('state')=='playing'
    if active and app:rows.append(('app',app,elapsed))
    if playing:
        title=str(media.get('title') or 'Untitled playback')[:200]
        source=str(media.get('source') or 'Media')[:90]
        rows.append(('media',title+' · '+source,elapsed))
    if app and (active or playing):rows.append(('screen','all',elapsed))
    for adapter,down,up in changes:
        rows.extend([('down',adapter,max(0,down)),('up',adapter,max(0,up))])
    with db:
        if playing:
            point=stamp.timestamp()
            previous=db.execute('SELECT rowid,ended,title FROM playback WHERE day=? ORDER BY rowid DESC LIMIT 1',(stamp.date().isoformat(),)).fetchone()
            label=title+' · '+source
            if previous and previous[2]==label and 0<=point-previous[1]<6:
                db.execute('UPDATE playback SET ended=?,seconds=seconds+? WHERE rowid=?',(point,elapsed,previous[0]))
            else:db.execute('INSERT INTO playback VALUES(?,?,?,?,?)',(stamp.date().isoformat(),point-elapsed,point,label,elapsed))
        db.executemany('INSERT INTO events VALUES(?,?,?,?,?) ON CONFLICT(day,hour,kind,label) DO UPDATE SET amount=amount+excluded.amount',
            [(stamp.date().isoformat(),stamp.hour,*row) for row in rows if row[-1]>0])

def activity_loop():
    global act_error,continuous,last_alert,last_notice
    last=None
    while True:
        time.sleep(3)
        try:
            with actlock:
                if not settings['enabled']:
                    last=None;continue
                try:sync_media()
                except OSError:pass
                now=time.monotonic()
                counters=ps.net_io_counters(pernic=True,nowrap=False)
                old=last;last=(now,counters)
                if not old or now-old[0]>9:continue
                dt=now-old[0]
                app,active=foreground()
                meta=current_media if settings['media'] and now-media_at<8 else {}
                changes=[(k,v.bytes_recv-old[1][k].bytes_recv,v.bytes_sent-old[1][k].bytes_sent) for k,v in counters.items() if k in old[1] and not k.lower().startswith(('loopback','lo ')) and k!='lo']
                with closing(connect()) as db:accumulate(db,datetime.datetime.now(),dt,app,active,meta,changes)
                continuous=continuous+dt if active else 0
                if settings['rules'] and continuous>=settings['breakMin']*60:
                    last_alert='Time for a screen break. Look away and stretch.'
                    last_notice=now;continuous=0
                act_error=''
        except Exception as e:act_error=type(e).__name__

def activity(q):
    global continuous,current_media
    with actlock:
        op=q.get('op')
        if op in ('save','clear'):
            if op=='clear':
                settings.update(enabled=False,media=False)
                continuous=0
            else:
                for k in ('enabled','media','rules'):settings[k]=bool(q.get(k))
                for k in ('budget','price','watts','breakMin'):settings[k]=max(1 if k=='breakMin' else 0,min(100000,float(q.get(k) or 0)))
                settings['name']=str(q.get('name','Player'))[:30]
                if not settings['enabled']:continuous=0
            with closing(connect()) as db,db:
                if op=='clear':
                    db.execute('PRAGMA secure_delete=ON')
                    db.execute('DELETE FROM events')
                    db.execute('DELETE FROM playback')
                db.execute('DELETE FROM options')
                db.execute('INSERT INTO options VALUES(?)',(json.dumps(settings),))
            try:sync_media()
            except OSError:pass
        today=datetime.date.today()
        period=q.get('period','today')
        end=today
        if period=='month':start=today.replace(day=1)
        elif period=='week':start=today-datetime.timedelta(days=6)
        elif period=='all':start=datetime.date(2000,1,1)
        elif period=='date':start=end=datetime.date.fromisoformat(q['date'])
        else:start=today
        rows=[];days=[];hours=[];timeline=[]
        if dbpath.exists():
            with closing(connect()) as db:
                filt=' FROM events WHERE day BETWEEN ? AND ? '
                pair=(str(start),str(end))
                timeline=db.execute('SELECT started,ended,title,seconds FROM playback WHERE day BETWEEN ? AND ? ORDER BY started DESC LIMIT 100',pair).fetchall()
                rows=db.execute('SELECT kind,label,sum(amount)'+filt+'GROUP BY kind,label ORDER BY sum(amount) DESC',pair).fetchall()
                days=db.execute('SELECT day,kind,sum(amount)'+filt+'GROUP BY day,kind ORDER BY day DESC',pair).fetchall()
                hours=db.execute('SELECT hour,kind,sum(amount)'+filt+'GROUP BY hour,kind',pair).fetchall()
        media='Off'
        if settings['enabled'] and settings['media']:
            media=current_media.get('state','Starting') if time.monotonic()-media_at<8 else 'No Windows media signal'
        return dict(timeline=timeline,config=settings.copy(),rows=rows,days=days,hours=hours,media=media,error=act_error,today=str(today),duration=continuous,alert=last_alert if time.monotonic()-last_notice<60 else '')

race=None
def telemetry(op):
    global race
    if op=='stop':
        if race:race.close()
        race=None
    if op=='start' and not race:
        sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        sock.bind(('127.0.0.1',20777));sock.setblocking(False)
        race=sock
    result={'enabled':bool(race)}
    if race:
        for _ in range(256):
            try:b=race.recv(4096)
            except BlockingIOError:break
            if len(b)<29 or struct.unpack_from('<H',b)[0]!=2024 or b[6]!=6:continue
            offset=29+60*b[27]
            if b[27]>=22 or len(b)<offset+19:continue
            speed,throttle,steer,brake,clutch,gear,rpm,drs=struct.unpack_from('<HfffBbHB',b,offset)
            result.update(speed=speed,gear=gear,rpm=rpm,drs=drs,throttle=round(throttle*100),brake=round(brake*100))
    return result

rulesfile=home/'automations.json'
try:automation=json.loads(rulesfile.read_text())
except (FileNotFoundError,ValueError):automation={'game':'','exe':'','alerts':False,'memory':90,'space':10}
auto_pid=None
seen_pid=None
def change_rules(q):
    global automation
    if q.get('save'):
        exe=q.get('exe','').strip()
        game=q.get('game','')
        if exe and (not exe.lower().endswith('.exe') or game not in library['games']):raise ValueError
        new=dict(exe=exe[:240],game=game,alerts=bool(q.get('alerts')),memory=max(50,min(100,int(q['memory']))),space=max(1,min(500,int(q['space']))))
        rulesfile.write_text(json.dumps(new))
        automation=new
    return dict(rules=automation,games=library['games'])

def auto_loop():
    global auto_pid,seen_pid
    while True:
        time.sleep(5)
        try:
            opt=automation
            run=session
            if run and run.get('auto'):
                if not opt['exe'] or not ps.pid_exists(run['auto']):
                    gaming({'op':'stop','only':run['id']})
                continue
            if not opt['exe']:
                seen_pid=None
                continue
            pid=next((p.pid for p in ps.process_iter(['name']) if (p.info['name'] or '').lower()==opt['exe'].lower()),None)
            if pid and pid!=seen_pid and not run and opt['game'] in library['games']:
                gaming(dict(op='start',key=opt['game'],pid=pid,profile='Balanced',auto=True))
            seen_pid=pid
        except (ValueError,ps.Error,OSError):continue

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        host='127.0.0.1:'+str(self.server.server_port)
        if (self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host
                or self.path!=route+'tools' or not self.headers.get('X-Nova')):
            return self.send_error(403)
        try:
            if self.headers['X-Nova'] in ('activity','automations'):
                n=int(self.headers.get('Content-Length',0))
                if not 0<n<=4096:raise ValueError
                body=json.dumps((activity if self.headers['X-Nova']=='activity' else change_rules)(json.loads(self.rfile.read(n)))).encode()
            elif self.headers['X-Nova'].startswith('cover-'):
                key=self.headers['X-Nova'][6:]
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=300000 or key not in library['games'] or not re.fullmatch('[0-9a-f]{1,32}',key):raise ValueError
                content=self.rfile.read(size)
                if not content.startswith(bytes.fromhex('ffd8ff')):raise ValueError
                (home/('art-'+key+'.jpg')).write_bytes(content)
                body=b'true'
            elif self.headers['X-Nova'] in ('gaming','prefs'):
                length=int(self.headers.get('Content-Length',0))
                if not 0<length<4096:raise ValueError
                body=json.dumps((gaming if self.headers["X-Nova"]=="gaming" else options)(json.loads(self.rfile.read(length)))).encode()
            else:
                body=json.dumps(utility(self.headers['X-Nova'])).encode()
        except (OSError,ValueError,RuntimeError,ps.Error,subprocess.SubprocessError):
            return self.send_error(409)
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') != '127.0.0.1:'+str(self.server.server_port):
            return self.send_error(403)
        if self.path == route:
            body, mime = page,'text/html'
        elif self.path == route+'metal.bundle.js':
            body,mime=(home/'metal.bundle.js').read_bytes(),'application/javascript'
        elif self.path.startswith(route+'cover/'):
            key=self.path.split('/')[-1]
            if not re.fullmatch('[0-9a-f]{1,32}',key):return self.send_error(404)
            try:body,mime=(home/('art-'+key+'.jpg')).read_bytes(),'image/jpeg'
            except OSError:return self.send_error(404)
        elif self.path.startswith(route+'log/'): 
            uid=self.path.split('/')[-1]
            if not re.fullmatch('[a-f0-9]{32}',uid) or not any(h['id']==uid for h in library['history']):return self.send_error(404)
            try:body,mime=(home/(uid+'.csv')).read_bytes(),'text/csv'
            except OSError:return self.send_error(404)
        elif self.path == route+'read':
            sample=monitor.read()
            running=session
            sample['tracking']=settings['enabled']
            sample['rules']=automation
            sample['recording']=bool(running)
            sample['breakAlert']=last_alert if time.monotonic()-last_notice<60 else ''
            sample['fps']=running['capture'].info()['fps'] if running else None
            body, mime = json.dumps(sample).encode(),'application/json'
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__=='__main__':
    threading.Thread(target=activity_loop,daemon=True).start()
    threading.Thread(target=auto_loop,daemon=True).start()
    with ThreadingHTTPServer(('127.0.0.1',0), Handler) as server:
        url = f'http://127.0.0.1:{server.server_port}{route}'
        print('Keep this window open while using NovaPulse. Close it to stop.')
        print('If your browser does not open, copy this address into Edge:',url,flush=True)
        if '--desktop' in sys.argv:
            print('READY '+url,flush=True)
            def supervise():
                sys.stdin.readline()
                if session:gaming({'op':'stop'})
                server.shutdown()
            threading.Thread(target=supervise,daemon=True).start()
        else:
            try:webbrowser.open(url)
            except OSError:pass
        try:server.serve_forever()
        finally:
            if media_proc and media_proc.poll() is None:media_proc.terminate()
            if session:gaming({'op':'stop'})
