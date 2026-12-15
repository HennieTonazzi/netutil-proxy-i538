#!/usr/bin/env python3
import json, base64, subprocess, os, time, re, hashlib

tasks = json.load(open('tasks.json'))['tasks']
DELAY = float(os.environ.get('SLOW', '1.0'))

REGEXES = [
    r'PARFIN_OTC_[A-Z_0-9]+\s*:\s*"[^"]{0,200}"',
    r'API_BASE[^,;\n]{0,140}',
    r'https?://[A-Za-z0-9._~:/?#\[\]@!$&\'()*+,;=%-]{4,150}',
    r'\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b',
    r'AIza[0-9A-Za-z_\-]{35}',
    r'eyJ[A-Za-z0-9_\-=\.]{20,}',
    r'AKIA[0-9A-Z]{16}',
    r'\b(?:sk|pk|ak)_[A-Za-z0-9_]{10,}',
    r'0x[0-9a-fA-F]{40}',
    r'[A-Za-z_$]{0,25}(?:apiBase|baseUrl|baseURL|apiUrl|API_URL|API_BASE|BACKEND_URL)[^,;\n]{0,140}',
    r'[A-Za-z_]{0,20}(?:clientId|client_id|tenantId|tenant_id)[^,;\n]{0,120}',
    r'[A-Za-z_]{0,20}(?:authority|redirectUri|redirect_uri|scopes?)[^,;\n]{0,160}',
    r'[A-Za-z_]{0,25}(?:apiKey|api_key|client_secret|clientSecret|supabase|supabaseKey|anonKey|firebaseConfig)[^,;\n]{0,140}',
    r'[A-Za-z_]{0,20}(?:parfin|otc-backend|transaction-gateway|cainvest|static-data|whitelabel)[A-Za-z0-9._/:-]{0,80}',
]


def scan(text):
    seen = []
    seen_set = set()
    for pat in REGEXES:
        try:
            for m in re.finditer(pat, text):
                s = m.group(0).strip()[:250]
                if not s or s in seen_set:
                    continue
                seen_set.add(s)
                seen.append(s)
                if len(seen) >= 500:
                    return seen
        except Exception:
            continue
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
        rec['body_b64'] = base64.b64encode(body[:600]).decode()
        rec['truncated'] = True
        rec['matches'] = scan(txt)
    else:
        rec['body_b64'] = base64.b64encode(body).decode()
    txt2 = body.decode('utf-8', 'replace')
    rec['assets'] = sorted(set(re.findall(r'["\'\(]([^"\'\s\\)<>]{1,160}\.(?:js|mjs|json|map))', txt2)))[:80]
    rec['title'] = (re.findall(r'<title[^>]*>(.{0,120}?)</title>', txt2, re.S) or [''])[0].strip()
    rec['urls'] = sorted(set(re.findall(r'https?://[A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-/]{0,80})?', txt2)))[:80]
    rec['jwt_like'] = len(re.findall(r'eyJ[A-Za-z0-9_\-]{10,}\.eyJ', txt2))
    rec['aiza_like'] = len(re.findall(r'AIza[0-9A-Za-z_\-]{30,}', txt2))
    rec['supa_like'] = len(re.findall(r'supabase', txt2, re.I))

    return rec


print("###RESULT_START###")
for t in tasks:
    print('@@@TASK@@@' + json.dumps(one(t)))
print("###RESULT_END###")
