import os
import app, subprocess, shutil, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from unittest.mock import patch

def mock_extract(url, options, cwd):
    if options[0]=='-j':
        return b'{"title":"Test clip","duration":1}'
    subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','color=green:s=320x180:d=1','-f','lavfi','-i','anullsrc','-shortest',cwd+'/source.mp4'],check=True)

with patch.object(app,'extract',mock_extract),app.ThreadingHTTPServer(('127.0.0.1',8787),app.Handler) as server,sync_playwright() as pw:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    browser=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox'])
    for width,url,fmt in [(390,'https://www.instagram.com/reel/Example123/','mp3'),(1280,'https://youtu.be/Example1234','mp4')]:
        p=browser.new_page(viewport={'width':width,'height':844})
        p.goto('http://'+app.HOST)
        assert p.evaluate('document.body.scrollWidth<=innerWidth')
        p.fill('#link','https://example.com/watch?v=Example1234')
        p.get_by_text('Paste a direct',exact=False).wait_for(timeout=3000)
        p.fill('#link',url)
        p.click('[data-type='+fmt+']')
        with p.expect_download(timeout=10000) as dl:
            p.click('#go')
        f=dl.value
        assert f.suggested_filename=='Test clip.'+fmt
        print(fmt,subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name','-of','csv=p=0',str(f.path())]))
        p.close()
    browser.close()
    server.shutdown()
