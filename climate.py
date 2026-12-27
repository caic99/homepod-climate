"""Local HomePod logger and read-only API. Uses the Python standard library."""
import json, os, re, sqlite3, subprocess, time, threading, unicodedata
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parent
PORT = 18764
DB = ROOT / "history.sqlite3"
status = {"error": "Waiting for the first check", "checked": None}

def parse(raw):
    raw = unicodedata.normalize('NFKC', raw.strip()).replace('−','-')
    try:
        pair = json.loads(raw)
    except ValueError:
        pair = raw.splitlines()
        if len(pair)==1:
            pair = re.split(r'[;|]|,\s*|\s+(?=[-+]?\d)',raw)
    if isinstance(pair,dict):
        pair = [pair.get("temperature"),pair.get("humidity")]
    if not isinstance(pair,list) or len(pair)!=2:
        raise ValueError("Expected temperature and humidity")
    def number(value,unit):
        match = re.fullmatch(r'\s*([-+]?\d+(?:[.,]\d+)?)\s*('+unit+r')?\s*',str(value),re.I)
        if not match:
            raise ValueError("Unexpected units or missing reading")
        return float(match[1].replace(',','.')), (match[2] or '').upper()
    t,u = number(pair[0],r'°?\s*[CF]|°|摄氏度')
    h,_ = number(pair[1],r'%')
    if u.endswith('F'):
        t = (t-32)*5/9
    if not (-50<=t<=70 and 0<=h<=100):
        raise ValueError("Reading out of range")
    return round(t,2),round(h,2)

def read(name):
    return subprocess.run(['/usr/bin/shortcuts','run',name,'--output-type','public.plain-text'],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=45,text=True).stdout.strip()

def sample():
    global status
    try:
        t,h = parse(read("HomePod Climate"))
        now = int(time.time())
        with sqlite3.connect(DB) as con:
            con.execute('INSERT OR IGNORE INTO readings VALUES (?,?,?)',(now,t,h))
        error = None
    except ValueError as exc:
        error = str(exc)
    except subprocess.TimeoutExpired:
        error = 'Shortcuts timed out'
    except subprocess.CalledProcessError:
        error = 'Run HomePod Climate in Shortcuts to check sensor access'
    except (OSError,sqlite3.Error) as exc:
        error = str(exc)
    status = dict(checked=int(time.time()),error=error)

def loop():
    while True:
        start = time.time()
        sample()
        time.sleep(max(10,300-(time.time()-start)))

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{PORT}', f'localhost:{PORT}'):
            return self.send_error(403)
        url = urlsplit(self.path)
        if url.path == '/':
            body = (ROOT/'index.html').read_bytes()
            mime = 'text/html'
        elif url.path == '/api/readings':
            try:
                hours = int(parse_qs(url.query).get('hours',['24'])[0])
                if not 1<=hours<=8784: raise ValueError
            except ValueError:
                return self.send_error(400)
            now = int(time.time())
            with sqlite3.connect(DB) as con:
                rows = con.execute('SELECT * FROM readings WHERE ts>=? ORDER BY ts',(now-hours*3600,)).fetchall()
                last = con.execute('SELECT * FROM readings ORDER BY ts DESC LIMIT 1').fetchone()
            body = json.dumps(dict(now=now,latest=last,rows=rows,**status)).encode()
            mime='application/json'
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*args):
        pass

if __name__=='__main__':
    os.umask(0o077)
    with sqlite3.connect(DB) as con:
        con.execute('CREATE TABLE IF NOT EXISTS readings(ts INTEGER PRIMARY KEY,temperature_c REAL NOT NULL,humidity_pct REAL NOT NULL)')
    server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    threading.Thread(target=loop,daemon=True).start()
    server.serve_forever()
