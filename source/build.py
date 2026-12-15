import json
kb=json.load(open('kb_index.json')); pages=json.load(open('pages.json'))
qs=[]
for l in open('q.txt',encoding='utf-8'):
    l=l.strip()
    if not l: continue
    y,p,u,t=l.split('|',3); qs.append({'y':y,'p':p,'u':int(u),'t':t})
mq=[]
for l in open('mq.txt',encoding='utf-8'):
    p=l.strip().split('|')
    if len(p)==8: mq.append({'u':int(p[0]),'q':p[1],'o':p[2:6],'a':int(p[6]),'e':p[7]})
print(len(mq),'mcqs')
def j(o): return json.dumps(o,ensure_ascii=False,separators=(',',':')).replace('</','<\\/').replace('<!--','<\\!--')
h=open('tpl.html',encoding='utf-8').read().replace('__KB__',j(kb)).replace('__PAGES__',j(pages)).replace('__Q__',j(qs)).replace('__MQ__',j(mq)).replace('__FMT__',open('fmt_all.json',encoding='utf-8').read().replace('</','<\\/')).replace('__PACK__',open('pack.b64').read())
import os;os.makedirs('/mnt/user-data/outputs',exist_ok=True)
open('/mnt/user-data/outputs/paper2_studio.html','w',encoding='utf-8').write(h)
print(len(qs),'questions',round(len(h)/1e6,2),'MB')
