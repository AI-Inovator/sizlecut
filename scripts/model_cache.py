"""Compact developer copy only. Prepare one public, digest-pinned model without any user data."""
import hashlib,json,os,shutil,ssl,sys,tempfile,time
from pathlib import Path
from urllib.request import ProxyHandler,HTTPSHandler,HTTPRedirectHandler,build_opener
from urllib.parse import urlsplit

PIN='https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2/resolve/4df90f75321148c3a29a9e2351b7ddf8f5b115a8/model.bin'
SIZE=1617884929
ALLOWED={'us.aws.cdn.hf.co','huggingface.co','cas-bridge.xethub.hf.co','cdn-lfs.huggingface.co','cdn-lfs.hf.co','cdn-lfs-us-1.hf.co'}
def safe(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname not in ALLOWED or u.username is not None or u.password is not None or u.port not in (443,None):
        raise ValueError('unrecognized model host')
    if any(k in u.path.lower() for k in ('login','auth/','sign-in','register')):raise ValueError('interactive access')
class Public(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        safe(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def progress(text):
    print(json.dumps(dict(type='progress',message=text,music='Music selection pending.')),flush=True)
def fetch(path,expected):
    safe(PIN)
    # No profile, browser, credentials, cookies, page scripts, forms or authorization handlers.
    proxy=os.environ.get('HTTPS_PROXY','') if sys.platform!='darwin' else ''
    proxies={'https':proxy} if proxy and urlsplit(proxy).username is None else {}
    op=build_opener(ProxyHandler(proxies),Public,HTTPSHandler(context=ssl.create_default_context()))
    total=0
    started=time.monotonic()
    with op.open(PIN,timeout=90) as src,path.open('xb') as out:
        safe(src.url)
        if src.status!=200 or src.headers.get_content_type() not in ('application/octet-stream','application/x-binary','binary/octet-stream'):
            raise ValueError('not a model')
        if int(src.headers.get('Content-Length',SIZE))!=SIZE:raise ValueError('wrong size')
        while True:
            block=src.read(4*1024*1024)
            if not block:break
            total+=len(block)
            if total>SIZE or time.monotonic()-started>3600:raise ValueError('transfer limit')
            out.write(block)
            progress('Preparing on-device speech · '+str(100*total//SIZE)+'%')
    if total!=SIZE or digest(path)!=expected:raise ValueError('incomplete model')
def prepare(folder,source):
    manifest=json.loads(Path(__file__).with_name('model.json').read_text())
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    if folder.is_symlink():raise ValueError('unsafe storage')
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        for name,expected in manifest.items():
            dst=folder/name
            if dst.is_symlink():raise ValueError('unsafe cache')
            if dst.is_file() and digest(dst)==expected:continue
            temp=Path(tmp)/name
            if name=='model.bin':
                progress('Preparing on-device speech · 1.62 GB on first use')
                fetch(temp,expected)
            else:shutil.copyfile(source/name,temp)
            if digest(temp)!=expected:raise ValueError('incorrect model file')
            os.replace(temp,dst)
def main():
    try:
        os.umask(0o077)
        prepare(Path(os.environ['SIZLECUT_MODEL']),Path(__file__).resolve().parents[2]/'model')
        print(json.dumps(dict(type='healthy')),flush=True)
    except Exception:
        print(json.dumps(dict(type='blocked',message='The local speech model could not be verified. No episode data was sent.')),flush=True)
        return 1
if __name__=='__main__':sys.exit(main())
