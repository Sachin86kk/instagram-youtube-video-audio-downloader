import json, re, shutil, subprocess, tempfile, threading, webbrowser, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, quote

HOST = '127.0.0.1:8787'
SLOTS = threading.BoundedSemaphore(3)
PAGE = Path(__file__).with_name('index.html').read_bytes()

def source(raw):
    raw = raw.strip()
    u = urlsplit(raw if '://' in raw else 'https://' + raw)
    host = u.netloc.lower().removeprefix('www.')
    if u.scheme in ('https', 'http'):
        if host == 'instagram.com':
            match = re.fullmatch(r'/(?:[\w.]+/)?(?:p|reels?|tv)/([a-zA-Z0-9_-]{5,32})/?', u.path)
            if match:
                return 'Instagram', 'https://www.instagram.com/p/' + match[1] + '/'
        if host in ('youtube.com','m.youtube.com','youtu.be'):
            vid = ''
            if host == 'youtu.be':
                vid = u.path.strip('/')
            elif u.path == '/watch':
                vid = parse_qs(u.query).get('v',[''])[0]
            elif re.fullmatch('/(shorts|embed|live)/[^/]+/?', u.path):
                vid = u.path.strip('/').split('/')[1]
            if re.fullmatch('[a-zA-Z0-9_-]{11}',vid):
                return 'YouTube','https://www.youtube.com/watch?v=' + vid
    raise ValueError('Paste a direct YouTube video, Short, Instagram Reel or video post link.')

def extract(url, options, cwd):
    cmd = ['yt-dlp','--ignore-config','--no-playlist','--playlist-items','1',
           '--no-progress','--socket-timeout','15','--retries','2','--abort-on-error',
           *options,'--',url]
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=600 if options[0]=='-f' else 65)
    if result.returncode:
        reason = result.stderr.decode(errors='replace').lower().replace("’", "'")
        messages = [
            (("not a bot", "confirm you're", "unusual traffic"), "The platform requires a human verification for this server. This link cannot be processed here."),
            (("private video", "is private"), "Private posts are unsupported. Choose a public video."),
            (("sign in", "log in", "login required", "requires authentication"), "The platform requires sign-in for this request. Only public, unrestricted links work."),
            (("429", "rate limit", "too many requests"), "The platform is limiting requests. Please try again later."),
            (("not available in your country", "geo restricted"), "This clip is unavailable in the server region."),
            (("403", "forbidden"), "The platform denied this server access to the clip."),
            (("video unavailable", "removed", "not found", "does not exist"), "Video unavailable. Check the link or try another public video."),
            (("requested format", "no video formats"), "No compatible track found for this clip."),
            (("timed out", "timeout"), "The source timed out. Please try again later."),
        ]
        for markers, message in messages:
            if any(marker in reason for marker in markers):
                raise ValueError(message)
        raise ValueError('Source unavailable. Check the public link or try a different clip.')
    return result.stdout

def convert(src, dest):
    opts = ['-vn','-c:a','libmp3lame','-b:a','192k'] if dest.suffix=='.mp3' else [
        '-map','0:v:0','-map','0:a:0?','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2',
        '-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p',
        '-c:a','aac','-b:a','192k','-movflags','+faststart']
    subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-i',str(src),*opts,str(dest)],
                   check=True, timeout=1800)

class Handler(BaseHTTPRequestHandler):
    def reply(self,data,status=200):
        page = isinstance(data,bytes)
        payload = data if page else json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type','text/html; charset=utf-8' if page else 'application/json')
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.headers.get('Host') != HOST or self.path != '/':
            return self.send_error(404)
        self.reply(PAGE)

    def do_POST(self):
        if (self.headers.get('Host') != HOST or self.headers.get('Origin') != 'http://'+HOST
            or self.headers.get('Content-Type')!='application/json' or self.path not in ('/info','/save')):
            return self.send_error(403)
        if not SLOTS.acquire(False):
            return self.reply({'error':'Busy. Try again shortly.'},429)
        try:
            size = int(self.headers.get('Content-Length',0))
            if not 0<size<8192:
                raise ValueError('Invalid link length.')
            data = json.loads(self.rfile.read(size))
            platform,url = source(data['url'])
            with tempfile.TemporaryDirectory() as folder:
                if self.path=='/info':
                    info=json.loads(extract(url,['-j','--skip-download'],folder).splitlines()[0])
                    if info.get('is_live') or info.get('vcodec')=='none':
                        raise ValueError('Choose a recorded video.')
                    return self.reply(dict(platform=platform,title=info.get('title') or platform,
                        creator=info.get('uploader'),duration=info.get('duration'),image=info.get('thumbnail')))
                fmt=data['format']
                if fmt not in ('mp3','mp4'):
                    raise ValueError('Select MP3 or MP4.')
                selector='ba/b' if fmt=='mp3' else 'bv*[height<=1080]+ba/b[height<=1080]/b/bv'
                extract(url,['-f',selector,'--match-filter','!is_live','-o','source.%(ext)s'],folder)
                src=next(Path(folder).glob('source.*'))
                dest=Path(folder)/('clip.'+fmt)
                convert(src,dest)
                title=re.sub(r'[^\w .-]','',data.get('title',''))[:55].strip(' .') or 'ClipDrop'
                self.send_response(200)
                self.send_header('Content-Type','video/mp4' if fmt=='mp4' else 'audio/mpeg')
                self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(title+'.'+fmt))
                self.send_header('Content-Length',str(dest.stat().st_size))
                self.end_headers()
                with dest.open('rb') as file:
                    shutil.copyfileobj(file,self.wfile)
        except (BrokenPipeError,ConnectionResetError):
            pass
        except FileNotFoundError:
            self.reply({'error':'Install yt-dlp and FFmpeg, then restart ClipDrop.'},503)
        except ValueError as e:
            self.reply({'error':str(e)},400)
        except subprocess.TimeoutExpired:
            self.reply({'error':'Timed out. Try a shorter video.'},504)
        except Exception:
            self.reply({'error':'Conversion failed. Check that the selected track exists and try again.'},422)
        finally:
            SLOTS.release()

if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',8787),Handler)
    print('ClipDrop running at http://'+HOST)
    if '--quiet' not in sys.argv:
        webbrowser.open('http://'+HOST)
    server.serve_forever()
