#!/usr/bin/env python3
"""クリップボードのメモ → 生成 → ブラウザの小さな画面で表示(コピー/採用ボタン付き)
ショートカットキーから起動する想定。外部には何も公開しない(127.0.0.1のみ)。"""
import json, subprocess, threading, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
import report

PAGE = """<!doctype html><html lang=ja><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>授業レポート</title>
<style>
:root{--bg:#f6f3ec;--card:#fffdf9;--text:#16203a;--sub:#7d8294;--line:#e4dfd2;--gold:#a8884a;--gold-s:#f1ead9;--navy:#16203a;--on:#e9d9ae;--ok:#3f8f6b;--warn:#b7791f;--shadow:0 1px 2px rgba(22,32,58,.04),0 10px 30px rgba(22,32,58,.06);--serif:-apple-system,BlinkMacSystemFont,"Hiragino Sans","Hiragino Kaku Gothic ProN",sans-serif}
@media(prefers-color-scheme:dark){:root{--bg:#080e1f;--card:#0f1830;--text:#ece8dc;--sub:#8b91a6;--line:#222d4a;--gold:#c9a96a;--gold-s:#1a2342;--navy:#c9a96a;--on:#0a1226;--ok:#5bb38a;--warn:#d9a441;--shadow:0 1px 2px rgba(0,0,0,.35),0 10px 30px rgba(0,0,0,.4)}}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;color:var(--text);font:15px/1.8 -apple-system,BlinkMacSystemFont,"Hiragino Sans",sans-serif;display:flex;justify-content:center;padding:44px 16px 56px;background:var(--bg)}
main{width:100%;max-width:580px;animation:fade .6s ease both}
@keyframes fade{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
header{display:flex;justify-content:space-between;align-items:flex-end;margin:0 2px 26px;padding-bottom:18px;border-bottom:1px solid var(--line);gap:12px;position:relative}
header::after{content:"";position:absolute;left:0;bottom:-1px;width:56px;height:2px;background:var(--gold)}
h1{font:700 23px/1.3 var(--serif);letter-spacing:.1em;margin:0}
header p{margin:4px 0 0;color:var(--sub);font-size:12.5px;letter-spacing:.04em}
.stats{display:flex;gap:22px}
.pill{text-align:right}
.pill b{display:block;font:600 22px/1.2 var(--serif);color:var(--gold);font-variant-numeric:tabular-nums}.pill span{font-size:11px;color:var(--sub);letter-spacing:.14em}
.card{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:18px 22px 12px;margin-bottom:16px;box-shadow:var(--shadow);transition:border-color .25s}
.card:focus-within{border-color:var(--gold)}
.label{display:block;font:600 12px/1 var(--serif);letter-spacing:.2em;color:var(--gold);margin-bottom:12px}
.label::before{content:"✦";margin-right:8px;font-size:9px;vertical-align:1px}
textarea{width:100%;border:0;outline:0;resize:none;background:transparent;color:inherit;font:inherit;padding:0;min-height:72px;overflow:hidden}
.foot{display:flex;justify-content:space-between;align-items:center;border-top:1px solid var(--line);padding-top:10px;margin-top:8px}
.count{font-size:12px;color:var(--sub);font-variant-numeric:tabular-nums;letter-spacing:.04em}
.count.ok::before{content:"●";font-size:8px;color:var(--ok);margin-right:6px;vertical-align:1px}.count.ng::before{content:"●";font-size:8px;color:var(--warn);margin-right:6px;vertical-align:1px}
button{font:inherit;cursor:pointer;border-radius:4px;transition:.2s}
.copy{font-size:12.5px;letter-spacing:.08em;padding:6px 18px;border:1px solid var(--line);background:transparent;color:var(--text)}
.copy:hover{border-color:var(--gold);color:var(--gold)}
.copy.done{border-color:var(--ok);color:var(--ok)}
.warn{color:var(--warn);font-size:13px;margin:0 2px 12px}
.actions{display:flex;gap:10px;margin-top:26px}
.primary{flex:1;padding:14px;border:1px solid var(--navy);background:var(--navy);color:var(--on);font-weight:600;font-size:15px;letter-spacing:.2em}
.primary:hover{filter:brightness(1.12)}
.ghost{padding:14px 20px;border:1px solid var(--line);background:transparent;color:var(--sub);letter-spacing:.06em}.ghost:hover{color:var(--text);border-color:var(--sub)}
.hint{text-align:center;color:var(--sub);font-size:12px;margin-top:16px;letter-spacing:.04em}
.fin{text-align:center;padding-top:18vh;animation:fade .6s both}
.ring{width:72px;height:72px;border-radius:50%;margin:0 auto 26px;display:grid;place-items:center;border:1px solid var(--gold)}
.ring svg{width:30px;height:30px;stroke:var(--gold);fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:40;stroke-dashoffset:40;animation:draw .6s .25s forwards}
@keyframes draw{to{stroke-dashoffset:0}}
.fin h2{font:600 20px/1.4 var(--serif);letter-spacing:.14em;margin:0 0 8px}.fin p{color:var(--sub);margin:0;font-size:13px;letter-spacing:.04em}
.fin .big{font:600 48px/1.1 var(--serif);color:var(--gold);margin-bottom:6px}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
<main id=app>
<header><div><h1>授業レポート</h1><p>__GREET__確認して、コピーするだけです</p></div>
<div class=stats><div class=pill><b>__TODAY__</b><span>今日</span></div><div class=pill><b>__TOTAL__</b><span>累計</span></div></div></header>
<section class=card><span class=label>良かった点</span><textarea id=g>__G__</textarea>
<div class=foot><span class=count id=gc></span><button class=copy id=gb onclick="cp('g','gb')">コピー</button></div></section>
<section class=card><span class=label>課題点</span><textarea id=i>__I__</textarea>
<div class=foot><span class=count id=ic></span><button class=copy id=ib onclick="cp('i','ib')">コピー</button></div></section>
<p class=warn>__W__</p>
<div class=actions><button class=primary onclick=ok()>採用して完了</button><button class=ghost onclick=done()>保存せず閉じる</button></div>
<p class=hint>「採用して完了」で、この文章が次回以降の文体の見本になります</p>
</main>
<script>
const $=id=>document.getElementById(id), LO=45, HI=115;
function fit(t){t.style.height='auto';t.style.height=t.scrollHeight+'px'}
function cnt(){for(const [t,c] of [['g','gc'],['i','ic']]){const n=$(t).value.length,e=$(c);
 e.textContent=n+'字';e.className='count '+(n>=LO&&n<=HI?'ok':'ng');fit($(t))}}
['g','i'].forEach(k=>$(k).addEventListener('input',cnt));cnt();
async function cp(t,b){await navigator.clipboard.writeText($(t).value);const e=$(b);e.textContent='コピーしました ✓';e.classList.add('done');
 setTimeout(()=>{e.textContent='コピー';e.classList.remove('done')},1800)}
const MSG=['お疲れさまでした','ありがとうございました','順調です','今日もありがとうございます','積み重ねが力になります'];
async function post(p,b){const r=await fetch(p,{method:'POST',body:JSON.stringify(b||{})});let d={};try{d=await r.json()}catch(e){}
 const msg=d.today?`<div class=big>${d.today}</div><h2>${MSG[d.today%MSG.length]}</h2><p>今日 ${d.today} 件目 ・ 累計 ${d.total} 件　このタブは閉じて大丈夫です</p>`:'<h2>閉じて大丈夫です</h2>';
 $('app').innerHTML='<div class=fin><div class=ring><svg viewBox="0 0 48 48"><path d="M12 25l9 9 16-18"/></svg></div>'+msg+'</div>';
 setTimeout(()=>window.close(),d.today?4000:300)}
function ok(){post('/accept',{good:$('g').value,issue:$('i').value})} function done(){post('/done')}
</script></html>"""

STATS = report.HERE / "stats.json"


def stats(bump=False):
    import datetime
    try:
        d = json.loads(STATS.read_text())
    except Exception:
        d = {}
    today = datetime.date.today().isoformat()
    if bump:
        d[today] = d.get(today, 0) + 1
        STATS.write_text(json.dumps(d))
    return d.get(today, 0), sum(d.values())


def status_page(err=None):
    style = PAGE[PAGE.index("<style>"):PAGE.index("</style>") + 8]
    if err:
        inner = f'<div class=fin><h2>うまくいきませんでした</h2><p>{err}</p><p style="margin-top:14px">直したら、もう一度ショートカットキーを押してください</p></div>'
        poll = ""
    else:
        inner = '<div class=fin><div class=ring><svg viewBox="0 0 48 48" style="stroke-dashoffset:0;animation:none"><path d="M24 8v8M24 32v8M8 24h8M32 24h8"/></svg></div><h2>生成中</h2><p>10秒ほどお待ちください</p></div>'
        poll = "<script>setInterval(async()=>{try{const r=await fetch('/ready');if((await r.json()).ready)location.reload()}catch(e){}},700)</script>"
    return f'<!doctype html><html lang=ja><meta charset=utf-8><title>授業レポート</title>{style}<main>{inner}</main>{poll}</html>'


finished = threading.Event()
html = ""
error = ""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        if self.path == "/ready":
            body, ctype = json.dumps({"ready": bool(html or error)}).encode(), "application/json"
        elif html:
            body, ctype = html.encode(), "text/html; charset=utf-8"
        else:
            body, ctype = status_page(error).encode(), "text/html; charset=utf-8"
        self.send_response(200); self.send_header("Content-Type", ctype); self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        out = b"{}"
        if self.path == "/accept":
            report.save_example(body["good"].strip(), body["issue"].strip())
            t, n = stats(bump=True)
            out = json.dumps({"today": t, "total": n}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(out)
        finished.set()


def notify(msg):
    subprocess.run(["osascript", "-e", f'display notification "{msg}" with title "授業レポート"'])


def main():
    global html, error
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    webbrowser.open(f"http://127.0.0.1:{srv.server_address[1]}/")   # まず画面を開く(失敗も画面に出す)

    memo = subprocess.run(["pbpaste"], capture_output=True, text=True).stdout
    if not memo.strip():
        error = "クリップボードが空です。Docのメモをコピーしてから押してください。"
    else:
        try:
            g, i, w = report.generate(memo)
        except Exception as e:
            error = "生成に失敗しました: " + str(e).replace("<", "&lt;")[:200]
        else:
            import datetime
            h = datetime.datetime.now().hour
            greet = "おはようございます。" if h < 11 else "お疲れさまです。" if h >= 17 else "こんにちは。"
            t, n = stats()
            esc = lambda x: x.replace("&", "&amp;").replace("<", "&lt;")
            html = (PAGE.replace("__GREET__", greet).replace("__TODAY__", str(t)).replace("__TOTAL__", str(n))
                    .replace("__G__", esc(g)).replace("__I__", esc(i)).replace("__W__", w or ""))
    finished.wait(timeout=1800 if html else 600)
    srv.shutdown()


if __name__ == "__main__":
    main()
