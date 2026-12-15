#!/usr/bin/env python3
import json, base64, subprocess, os, time

tasks = json.load(open('tasks.json'))['tasks']
DELAY = float(os.environ.get('SLOW', '1.5'))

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
    return {
        'id': t.get('id'),
        'err': r.stderr[-300:],
        'status': hdr.split(b'\n')[0].decode('latin1', 'replace').strip(),
        'headers': hdr.decode('latin1', 'replace'),
        'body_b64': base64.b64encode(body).decode(),
        'body_len': len(body),
    }

print("###RESULT_START###")
for t in tasks:
    print('@@@TASK@@@' + json.dumps(one(t)))
print("###RESULT_END###")
