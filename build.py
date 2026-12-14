"""Build a clean, portable NovaPulse Windows x64 release."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
FILES = ('metal.bundle.js', 'metal.bundle.js.LEGAL.txt', 'METAL-NOTICES.txt', 'NovaPulse.cs', 'NovaPulse.ico', 'dashboard.py', 'ui.html', 'sensors.ps1',
         'media.ps1', 'import_v5.py', 'Import-V5.cmd', 'Start.cmd', 'START HERE.txt',
         'README.txt', 'qr.js', 'fflate.js', 'QR-LICENSE.txt', 'fflate-LICENSE.txt',
         'PresentMon-LICENSE.txt', 'WebView2-LICENSE.txt', 'WebView2-NOTICE.txt')


def fetch(url, digest):
    cache = ROOT / '.cache'
    cache.mkdir(exist_ok=True)
    path = cache / url.rsplit('/', 1)[1]
    if not path.exists():
        with urlopen(url, timeout=120) as response:
            data = response.read()
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Unexpected SHA-256 for ' + str(path))
    if not path.exists():
        path.write_bytes(data)
    return path


def stage(out):
    out.mkdir()
    for name in FILES:
        shutil.copyfile(ROOT / name, out / name)
    runtime = fetch('https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip',
                    '76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0')
    wheel = fetch('https://files.pythonhosted.org/packages/b4/90/e2159492b5426be0c1fef7acba807a03511f97c5f86b3caeda6ad92351a7/psutil-7.2.2-cp37-abi3-win_amd64.whl',
                  'eb7e81434c8d223ec4a219b5fc1c47d0417b12be7ea866e24fb5ad6e84b3d988')
    for path in (runtime, wheel):
        with ZipFile(path) as archive:
            archive.extractall(out / 'runtime')
    sdk = fetch('https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.2903.40/microsoft.web.webview2.1.0.2903.40.nupkg',
                'ef128016dd1e51c59178c827ed5b8aa3322c57afa8675d930f8109505542ad74')
    with ZipFile(sdk) as archive:
        for name in ('lib/net462/Microsoft.Web.WebView2.Core.dll',
                     'lib/net462/Microsoft.Web.WebView2.WinForms.dll',
                     'build/native/x64/WebView2Loader.dll'):
            (out / Path(name).name).write_bytes(archive.read(name))
    pm = fetch('https://github.com/GameTechDev/PresentMon/releases/download/v2.6.1/PresentMon-2.6.1-x64.exe',
               '809c339627136cb618b1c702a330045614d90bed42a9a4c74f0d817d8142845a')
    shutil.copyfile(pm, out / 'PresentMon.exe')


if __name__ == '__main__':
    compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp) / 'Ultimate'
        stage(out)
        subprocess.run([str(compiler), '/target:winexe', '/platform:x64', '/win32icon:NovaPulse.ico',
                        '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll', '/r:Microsoft.CSharp.dll',
                        '/r:Microsoft.Web.WebView2.Core.dll', '/r:Microsoft.Web.WebView2.WinForms.dll',
                        'NovaPulse.cs'], cwd=out, check=True)
        (ROOT / 'dist').mkdir(exist_ok=True)
        print(shutil.make_archive(str(ROOT / 'dist/NovaPulse-Ultimate'), 'zip', temp, 'Ultimate'))
