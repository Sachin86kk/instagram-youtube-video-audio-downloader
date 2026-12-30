import time, json, subprocess, tempfile, threading, re
from pathlib import Path
from flask import Flask, request, send_file
from app import source, extract, PAGE

web = Flask(__name__)
web.config['MAX_CONTENT_LENGTH'] = 8192
busy = threading.Lock()
history = {}
page = PAGE.decode().replace('Local mode','Online').replace('Only save content','Up to 10 minutes per clip. Only save content')

def allowed():
    ip = request.headers.get('CF-Connecting-IP') or request.remote_addr
    now = time.monotonic()
    for addr in list(history):
        if history[addr][-1] < now-60:
            del history[addr]
    if len(history)>=4096:
        return False
    recent = [t for t in history.get(ip,[]) if t>now-60]
    if len(recent)>=10:
        return False
    history[ip]=recent+[now]
    return True

@web.get('/')
def home():
    return page,200,{'Referrer-Policy':'no-referrer','X-Frame-Options':'DENY'}

@web.get('/health')
def health():
    return 'ok'

@web.post('/info')
@web.post('/save')
def download():
    if not busy.acquire(False):
        return {'error':'Another clip is processing. Try again shortly.'},429
    try:
        if not allowed():
            return {'error':'Please wait a minute before trying again.'},429
        if not request.is_json:
            return {'error':'Expected JSON'},400
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or not isinstance(data.get('url'),str):
            return {'error':'Paste a valid video URL.'},400
        platform,url=source(data['url'])
        with tempfile.TemporaryDirectory() as folder:
            if request.path=='/info':
                info=json.loads(extract(url,['-j','--skip-download'],folder).splitlines()[0])
                if info.get('is_live') or (info.get('duration') or 0)>600 or info.get('vcodec')=='none':
                    raise ValueError('Choose a recorded video up to 10 minutes long.')
                return dict(platform=platform,title=info.get('title') or platform,
                    creator=info.get('uploader'),duration=info.get('duration'),image=info.get('thumbnail'))
            fmt=data['format']
            if fmt not in ('mp4','mp3'):
                raise ValueError('Invalid format')
            selector='ba/b' if fmt=='mp3' else 'b[ext=mp4][height<=1280]/bv[ext=mp4][height<=1280]+ba[ext=m4a]/b[height<=1280]/bv[height<=1280]'
            extract(url,['-f',selector,'--match-filter','!is_live & duration<=?600',
                '--max-filesize','80M','-o','source.%(ext)s'],folder)
            src=next(Path(folder).glob('source.*'))
            dest=Path(folder)/('clip.'+fmt)
            opts=['-vn','-c:a','libmp3lame','-b:a','192k'] if fmt=='mp3' else [
                '-map','0:v:0','-map','0:a:0?','-c:v','copy' if src.suffix=='.mp4' else 'libx264',
                '-threads','1','-c:a','aac','-movflags','+faststart']
            subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-i',str(src),'-t','600',*opts,str(dest)],check=True,timeout=180)
            if dest.stat().st_size>90*1024**2:
                raise ValueError('File too large. Try a shorter clip.')
            title=re.sub(r'[^\w .-]','',data.get('title',''))[:55].strip(' .') or 'ClipDrop'
            response=send_file(dest,as_attachment=True,download_name=title+'.'+fmt,conditional=False)
            from urllib.parse import quote
            response.headers['Content-Disposition']="attachment; filename*=UTF-8''"+quote(title+'.'+fmt)
            return response
    except ValueError as e:
        return {'error':str(e)},400
    except Exception:
        return {'error':'Track unavailable or file too large. Try a smaller public clip.'},422
    finally:
        busy.release()
