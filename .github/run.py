#!/usr/bin/env python3
import json, base64, subprocess, os, time, re, hashlib

tasks = json.load(open('tasks.json'))['tasks']
DELAY = float(os.environ.get('SLOW', '1.0'))

PATS = [
    'apiBase', 'baseUrl', 'baseURL', 'API_BASE', 'BACKEND_URL', 'clientId', 'client_id',
    'tenantId', 'authority', 'redirectUri', 'redirect_uri', 'scope', 'scopes',
    'apiKey', 'api_key', 'firebase', 'supabase', 'anon', 'secret', 'client_secret',
    'parfin', 'otc-backend', 'transaction-gateway', 'cainvest', 'client-id',
    'X-Client-Id', 'x-api-key', 'authorization', 'bearer', 'token', 'msal',
    'login.microsoftonline', 'static-data', 'whitelabel', 'https://', 'wss://',
    'AKIA', 'eyJ', 'sk_', 'ak_', 'pk_', '0x',
]


def scan(text):
    lines = text.splitlines()
    seen = []
    seen_set = set()
    for ln in lines:
        s = ln.strip()
        if not s or len(s) > 4000:
            continue
        low = s.lower()
        hit = False
        for p in PATS:
            if p.lower() in low:
                hit = True
                break
        if not hit:
            continue
        k = s[:300]
        if k in seen_set:
            continue
        seen_set.add(k)
        seen.append(s[:300])
        if len(seen) >= 200:
            break
    return seen


def one(t):
    time.sleep(t.get('delay', DELAY))
    hdr_p = '/tmp/h_%s' % t.get('id')
    body_p = '/tmp/b_%s' % t.get('id')
    rb_p = '/tmp/rb_%s' % t.get('id')
    for p in (hdr_p, body_p):
        if os.path.exists(p):
            os.remove(p)
    cmd = ['curl', '-sS', '--max-time', '40', '-D', hdr_p, '-o', body_p]
    if t.get('follow'):
        cmd.append('-L')
    cmd += ['-X', str(t.get('method', 'GET'))]
    for k, v in (t.get('headers') or {}).items():
        cmd += ['-H', str(k) + ': ' + str(v)]
    if t.get('body'):
        open(rb_p, 'w').write(t['body'])
        cmd += ['--data-binary', '@' + rb_p]
    cmd.append(t['url'])
    r = subprocess.run(cmd, capture_output=True, text=True)
    hdr = open(hdr_p, 'rb').read() if os.path.exists(hdr_p) else b''
    body = open(body_p, 'rb').read() if os.path.exists(body_p) else b''
    rec = {
        'id': t.get('id'),
        'err': r.stderr[-300:],
        'status': hdr.split(b'\n')[0].decode('latin1', 'replace').strip(),
        'headers': hdr.decode('latin1', 'replace'),
        'body_len': len(body),
        'sha256': hashlib.sha256(body).hexdigest()[:16],
    }
    if len(body) > 20000:
        txt = body.decode('utf-8', 'replace')
        rec['body_b64'] = base64.b64encode(body[:1500]).decode()
        rec['truncated'] = True
        rec['matches'] = scan(txt)
    else:
        rec['body_b64'] = base64.b64encode(body).decode()
    txt2 = body.decode('utf-8', 'replace')
    rec['assets'] = sorted(set(re.findall(r'["\'\(]([^"\'\s\\)<>]{1,160}\.(?:js|mjs|json|map))', txt2)))[:80]
    rec['title'] = (re.findall(r'<title[^>]*>(.{0,120}?)</title>', txt2, re.S) or [''])[0].strip()

    return rec


print("###RESULT_START###")
for t in tasks:
    print('@@@TASK@@@' + json.dumps(one(t)))
print("###RESULT_END###")
