"""毛球日和本機展示伺服器。只監聽 127.0.0.1；非正式公開營運用途。"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote
from http.cookies import SimpleCookie
from datetime import datetime, date, timedelta, timezone
import json, sqlite3, secrets, time, hmac, re, mimetypes, os, threading, webbrowser, argparse

ROOT=Path(__file__).resolve().parent
DB=ROOT/'data'/'orders.sqlite3'
MENU={1:('犬犬基礎洗澡','犬美容',500),2:('犬犬全套美容','犬美容',1100),3:('貓咪基礎洗護','貓美容',900),4:('貓咪梳毛護理','貓美容',450),5:('指甲修剪','加購護理',150),6:('深層毛髮護理','加購護理',350)}
STATUSES=('待確認','已確認','美容中','已完成','已取消')
TZ=timezone(timedelta(hours=8))
PASSWORD=os.environ.get('PAW_ADMIN_PASSWORD') or '1234546789'
SESSIONS={}
LOCK=threading.Lock()
ATTEMPTS=[]
PUBLIC={'index.html','booking.html','offers.html','gallery.html','environment.html','style.css','app.js','admin.html','admin.css','admin.js'}
IMAGE_NAMES={p.name for p in (ROOT/'images').glob('*.webp')}
def db():
    c=sqlite3.connect(DB);c.row_factory=sqlite3.Row;return c
def init():
    DB.parent.mkdir(exist_ok=True)
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS orders (
          id TEXT PRIMARY KEY, created TEXT NOT NULL, status TEXT NOT NULL,
          customer TEXT NOT NULL, phone TEXT NOT NULL, petname TEXT NOT NULL,
          type TEXT NOT NULL, weight TEXT NOT NULL, date TEXT NOT NULL, time TEXT NOT NULL,
          note TEXT NOT NULL, items TEXT NOT NULL, promo TEXT NOT NULL,
          subtotal INTEGER NOT NULL, discount INTEGER NOT NULL, total INTEGER NOT NULL)""")
def validate_order(p):
    if not isinstance(p,dict): raise ValueError('資料格式錯誤')
    limits={'customer':40,'phone':20,'petname':40,'type':10,'weight':40,'date':10,'time':5,'note':100}
    o={}
    for k,n in limits.items():
        v=p.get(k,'')
        if not isinstance(v,str) or len(v.strip())>n or (k!='note' and not v.strip()):raise ValueError('請完整填寫預約資料')
        o[k]=v.strip()
    if o['type'] not in ('狗狗','貓咪'):raise ValueError('寵物種類不正確')
    if not re.fullmatch(r'[0-9+ ()-]{8,20}',o['phone']):raise ValueError('請輸入有效聯絡電話')
    try: d=date.fromisoformat(o['date'])
    except ValueError:raise ValueError('預約日期不正確')
    if d<datetime.now(TZ).date():raise ValueError('請選擇今天或之後的日期')
    if o['time'] not in [f'{h:02}:00' for h in range(10,19)]:raise ValueError('預約時段不正確')
    cart=p.get('cart')
    if not isinstance(cart,dict) or not cart:raise ValueError('請先加入美容服務')
    items=[]; dogs=[]; care=0; sub=0
    for key,q in cart.items():
        if key not in tuple(map(str,MENU)) or type(q) is not int or not 1<=q<=99:raise ValueError('服務數量不正確')
        name,cat,price=MENU[int(key)]
        if (cat=='犬美容' and o['type']!='狗狗') or (cat=='貓美容' and o['type']!='貓咪'):raise ValueError('服務與寵物種類不符')
        items.append({'id':int(key),'name':name,'quantity':q,'price':price});sub+=price*q
        if cat=='犬美容':dogs.extend([price]*q)
        if cat=='加購護理':care+=q
    promo=p.get('promo','')
    if promo not in ('','PAW100','DOG20','CARE100'):raise ValueError('優惠代碼不正確')
    discount=0
    if promo=='PAW100' and sub>=1000:discount=100
    elif promo=='DOG20' and len(dogs)>=2:discount=sorted(dogs,reverse=True)[1]//5
    elif promo=='CARE100' and care and any(MENU[i['id']][1]!='加購護理' for i in items):discount=100
    o.update(items=items,promo=promo,subtotal=sub,discount=discount,total=sub-discount)
    return o
class Handler(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args):
        # Do not log personal data or credentials.
        print(f'{self.command} {urlsplit(self.path).path}')
    def send(self,data,code=200,mime='application/json; charset=utf-8',extra=None):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY')
        if extra:
            for k,v in extra.items():self.send_header(k,v)
        self.end_headers();self.wfile.write(data)
    def invalid(self,msg,code=400):self.send({'error':msg},code)
    def body(self):
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('需使用 JSON 格式')
        n=int(self.headers.get('Content-Length','0'))
        if not 0<n<=20000:raise ValueError('資料大小不正確')
        return json.loads(self.rfile.read(n))
    def same_origin(self):
        origin=self.headers.get('Origin')
        return origin is None or origin==f"http://{self.headers.get('Host')}"
    def host_ok(self):
        return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
    def token(self):
        try:return SimpleCookie(self.headers.get('Cookie',''))['paw_session'].value
        except (KeyError,ValueError):return ''
    def auth(self):
        with LOCK:return SESSIONS.get(self.token(),0)>time.time()
    def do_GET(self):
        if not self.host_ok():return self.invalid('請使用本機網址',403)
        path=unquote(urlsplit(self.path).path)
        if path=='/api/session':return self.send({'authenticated':self.auth()})
        if path=='/api/orders':
            if not self.auth():return self.invalid('請先登入',401)
            with db() as c:
                rows=[dict(r) for r in c.execute('SELECT * FROM orders ORDER BY created DESC, id DESC')]
            for row in rows:row['items']=json.loads(row['items'])
            return self.send({'orders':rows})
        file='index.html' if path=='/' else path.lstrip('/')
        if file not in PUBLIC and not (file.startswith('images/') and file[7:] in IMAGE_NAMES):return self.invalid('找不到頁面',404)
        p=ROOT/file
        if not p.is_file():return self.invalid('找不到頁面',404)
        mime=mimetypes.guess_type(p.name)[0] or 'application/octet-stream'
        if mime.startswith('text/') or mime=='application/javascript':mime+='; charset=utf-8'
        self.send(p.read_bytes(),mime=mime)
    def do_POST(self):
        if not self.host_ok() or not self.same_origin():return self.invalid('不允許跨站操作',403)
        path=urlsplit(self.path).path
        try:
            payload=self.body()
            if not isinstance(payload,dict):raise ValueError('資料格式錯誤')
            if path=='/api/orders':
                o=validate_order(payload)
                o.update(id='PS-'+datetime.now(TZ).strftime('%y%m%d')+'-'+secrets.token_hex(4).upper(),created=datetime.now(TZ).isoformat(timespec='seconds'),status='待確認')
                saved=dict(o);saved['items']=json.dumps(o['items'],ensure_ascii=False)
                keys=list(saved)
                with db() as c:
                    c.execute(f"INSERT INTO orders ({','.join(keys)}) VALUES ({','.join('?' for _ in keys)})",tuple(saved.values()))
                return self.send({'id':o['id'],'status':o['status'],'subtotal':o['subtotal'],'discount':o['discount'],'total':o['total']},201)
            if path=='/api/login':
                guess=payload.get('password','')
                if not isinstance(guess,str):raise ValueError('密碼格式錯誤')
                with LOCK:
                    ATTEMPTS[:]=[t for t in ATTEMPTS if time.time()-t<60]
                    if len(ATTEMPTS)>=8:return self.invalid('登入嘗試過多，請一分鐘後再試',429)
                    if not hmac.compare_digest(guess.encode(),PASSWORD.encode()):
                        ATTEMPTS.append(time.time());return self.invalid('密碼錯誤',401)
                    ATTEMPTS.clear();token=secrets.token_urlsafe(32);SESSIONS[token]=time.time()+8*3600
                return self.send({'ok':True},extra={'Set-Cookie':f'paw_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=28800'})
            if path=='/api/logout':
                with LOCK:SESSIONS.pop(self.token(),None)
                return self.send({'ok':True},extra={'Set-Cookie':'paw_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'})
            if path=='/api/status':
                if not self.auth():return self.invalid('請先登入',401)
                status=payload.get('status');oid=payload.get('id')
                if not isinstance(oid,str) or status not in STATUSES:raise ValueError('訂單或狀態不正確')
                with db() as c:
                    if not c.execute('UPDATE orders SET status=? WHERE id=?',(status,oid)).rowcount:return self.invalid('找不到訂單',404)
                return self.send({'ok':True})
            return self.invalid('找不到功能',404)
        except (ValueError,TypeError,OverflowError) as e:return self.invalid(str(e) if isinstance(e,ValueError) else '資料格式錯誤')
        except sqlite3.Error:return self.invalid('資料庫暫時無法儲存，請稍後重試',500)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--port',type=int,default=8000);ap.add_argument('--no-browser',action='store_true');a=ap.parse_args()
    init();srv=ThreadingHTTPServer(('127.0.0.1',a.port),Handler)
    url=f'http://127.0.0.1:{srv.server_port}'
    print(f'\n毛球日和已啟動！\n網站：{url}/\n店家後台：{url}/admin.html\n本次後台登入密碼：{PASSWORD}\n保持此視窗開啟，Ctrl+C 停止。',flush=True)
    if not a.no_browser:webbrowser.open(url+'/')
    try:srv.serve_forever()
    except KeyboardInterrupt:pass
    finally:srv.server_close()
if __name__=='__main__':main()
