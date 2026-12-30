import os, json, secrets, subprocess, tempfile, threading, re
from pathlib import Path
from flask import Flask, request, send_file
from app import source, extract, PAGE

web = Flask(__name__)
web.config['MAX_CONTENT_LENGTH'] = 8192
key = os.environ['CLIP_KEY']
assert len(key) >= 12
busy = threading.Lock()
page = PAGE.decode().replace('Local mode','Online').replace(
    '</h2>', '''</h2><input id="access" type="password" autocomplete="off"
    placeholder="Personal access code" aria-label="Personal access code"
    >''').replace(
    'input.oninput=scan;', '''input.oninput=scan;
const access=$('access');
try{access.value=localStorage.getItem('clipKey')||''}catch{}
if(access.value)access.hidden=true;
const badge=document.querySelector('.badge');
badge.style.cursor='pointer';badge.title='Change access code';
badge.onclick=()=>{access.hidden=!access.hidden;if(!access.hidden)access.focus()};

access.onchange=()=>{try{localStorage.setItem('clipKey',access.value.trim())}catch{}scan()};''').replace(
    "headers:{'Content-Type'", "headers:{'X-Clip-Key':$('access').value.trim(),'Content-Type'").replace(
    "if(!r.ok)throw", "if(r.status===403)access.hidden=false;if(!r.ok)throw").replace(
    'Only save content','Up to 10 minutes per clip. Only save content')

@web.get('/')
def home():
    return page,200,{'Referrer-Policy':'no-referrer','X-Frame-Options':'DENY'}

@web.get('/health')
def health():
    return 'ok'

@web.post('/info')
@web.post('/save')
def download():
    if not secrets.compare_digest(request.headers.get('X-Clip-Key','').encode(),key.encode()):
        return {'error':'Enter your personal access code above the video link.'},403
    if not busy.acquire(False):
        return {'error':'Another clip is processing. Try again shortly.'},429
    try:
        data=request.get_json()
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
