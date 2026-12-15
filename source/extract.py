import fitz,json,re,sys,collections,warnings
warnings.filterwarnings('ignore')
SRC='/mnt/user-data/uploads/Computer_Engineer_Paper_II_Complete_Notes.pdf'
NUM=re.compile(r'^\s*(\d{1,2})[.)]\s+')
def flags(f): return (1 if 'Bold' in f else 0)|(2 if 'Italic' in f else 0)|(4 if 'Mono' in f else 0)
def mergeruns(rs):
    out=[]
    for t,f in rs:
        if not t: continue
        if out and out[-1][1]==f: out[-1][0]+=t
        else: out.append([t,f])
    return out
def joinlines(lines):
    rs=[];prev=None
    for ln in lines:
        r=[[re.sub(r'\s+',' ',t),f] for t,f in ln['runs']]
        if prev is not None and r:
            if rs and rs[-1][0].rstrip().endswith('-') and not rs[-1][0].rstrip().endswith(' -'):
                rs[-1][0]=rs[-1][0].rstrip()
            else:
                rs.append([' ',rs[-1][1] if rs else 0])
        rs+= r;prev=ln
    m=mergeruns(rs)
    if m: m[0][0]=m[0][0].lstrip();m[-1][0]=m[-1][0].rstrip()
    return [x for x in m if x[0]!='']
def cell(s):
    parts=[x.strip() for x in (s or '').split('\n') if x.strip()];o=''
    for x in parts: o=(o[:-1]+x if o.endswith('-') and not o.endswith(' -') else (o+' '+x if o else x))
    return o
def extract_page(p):
    H=p.rect.height;items=[]
    cap_pos=[]
    d=p.get_text('dict')
    lines=[]
    for b in d['blocks']:
        for l in b.get('lines',[]):
            sp=[s for s in l['spans'] if s['text'].strip()]
            if not sp: continue
            y0=l['bbox'][1]
            if y0<45 or y0>800: continue
            lines.append(dict(x=l['bbox'][0],y=y0,y1=l['bbox'][3],sz=round(sp[0]['size'],1),f=sp[0]['font'].split('+')[-1].replace('Liberation',''),runs=[[s['text'],flags(s['font'])] for s in l['spans']],text=''.join(s['text'] for s in l['spans']).strip()))
    for l in lines:
        l['runs']=mergeruns(l['runs'])
    lines.sort(key=lambda l:(round(l['y']),l['x']))
    tabs=[]
    try:
        for t in p.find_tables().tables:
            rows=[[cell(c) for c in r] for r in t.extract()]
            rows=[r for r in rows if any(r)]
            if len(rows)<2 or len(rows[0])<2: continue
            above=[l for l in lines if l['y']<t.bbox[1] and t.bbox[1]-l['y']<70 and l['sz']==9.0 and l['f']=='Sans-Bold' and l['text'].startswith('Table')]
            hdrbold=all(l['f']=='Sans-Bold' for l in lines if t.bbox[0]<=l['x']<=t.bbox[2] and abs(l['y']-t.bbox[1])<14)
            if above or (len(rows)>=3 and hdrbold): tabs.append((t.bbox,rows))
    except Exception as e: pass
    def intab(l):
        cy=(l['y']+l['y1'])/2
        return any(b[0]-2<=l['x']<=b[2] and b[1]-2<=cy<=b[3]+2 for b,_ in tabs)
    lines=[l for l in lines if not intab(l)]
    toks=[]
    for l in lines:
        f,s,t=l['f'],l['sz'],l['text']
        if f=='Sans-Bold' and s==13.0 and re.match(r'^\d+\.\d+',t): k='H1N'
        elif f=='Sans-Bold' and s==15.0: k='H1'
        elif f=='Sans-Bold' and s==12.0: k='H2'
        elif f=='Serif-Bold' and s==8.0 and t.startswith('■'): k='H3'
        elif f=='Sans-Bold' and s==8.8: k='LABEL'
        elif f=='Sans-Bold' and re.match(r'^QUESTION\b',t): k='QL'
        elif f=='Sans-Bold' and t=='ANSWER': k='AL'
        elif f=='Sans-Bold' and s==9.0 and re.match(r'^(Figure|Table)\b',t): k='CAP'
        elif 'Mono' in f: k='CODE'
        elif f.startswith('Serif') and s>=11: k='BODY'
        elif f.startswith('Serif') and 10<=s<11: k='BOX'
        else: k='SMALL'
        toks.append((l['y'],k,l))
    for b,rows in tabs: toks.append((b[1],'TABLE',(b,rows)))
    for i,(y,k,l) in enumerate(toks):
        if k=='H1N':
            near=[t for t in toks if t[1]=='H1' and abs(t[0]-y)<8]
            if near: toks[i]=(near[0][0]-0.5,k,l)
    toks.sort(key=lambda x:x[0])
    out=[];fig=[];grp=[];code=[];box=None;pendnum='';pendtab=None
    def flush_grp(lines,base=51):
        bl=[];cur=None
        for l in lines:
            thr=1.12*1.5*l['sz'];isn=NUM.match(l['text']);ind=l['x']-base>=12
            new=cur is None or l['y']-cur['last']>thr or isn or (ind!=cur['ind'])
            if new:
                cur={'ls':[l],'last':l['y'],'ind':ind,'num':isn.group(1) if isn else None};bl.append(cur)
            else: cur['ls'].append(l);cur['last']=l['y']
        res=[]
        for c in bl:
            r=joinlines(c['ls'])
            if c['num'] is not None and r:
                r[0][0]=NUM.sub('',r[0][0],1)
            kind='li' if (c['num'] is not None or c['ind']) else 'p'
            it={'k':kind,'r':r}
            if c['num'] is not None: it['n']=c['num']
            res.append(it)
        merged=[]
        for it in res:
            if it['k']=='li':
                ordered='n' in it
                if merged and merged[-1]['k']=='list' and merged[-1]['o']==ordered: merged[-1]['i'].append({'r':it['r'],**({'n':it['n']} if ordered else {})})
                else: merged.append({'k':'list','o':ordered,'i':[{'r':it['r'],**({'n':it['n']} if ordered else {})}]})
            else: merged.append({'k':'p','r':it['r']})
        return merged
    def f_grp():
        nonlocal grp
        if grp: out.extend(flush_grp(grp));grp=[]
    def f_code():
        nonlocal code
        if code:
            out.append({'k':'code','t':'\n'.join(' '*max(0,int((c['x']-code[0]['x'])/5))+''.join(t for t,_ in c['runs']).strip() for c in code)});code=[]
    def f_fig(cap=None):
        nonlocal fig
        if fig or cap:
            rows=collections.OrderedDict()
            for l in fig: rows.setdefault(round(l['y']/4),[]).append(l)
            txt=['   '.join(x['text'] for x in sorted(r,key=lambda z:z['x'])) for _,r in sorted(rows.items())]
            out.append({'k':'fig','cap':cap,'t':txt});fig=[]
    def f_box():
        nonlocal box
        if box:
            out.append({'k':'box','label':box['label'],'b':flush_grp(box['ls'],box['x'])});box=None
    for y,k,l in toks:
        if k in('QL','AL'):
            f_grp();f_code();f_fig();f_box();out.append({'k':'qlabel' if k=='QL' else 'alabel','t':l['text']});continue
        if k in('BODY','H1N','H1','H2','H3','LABEL','CAP','TABLE','CODE') or (k=='BOX' and box is None): 
            if k!='BOX':
                if box and k!='LABEL': pass
        if k=='BOX' and box is not None: box['ls'].append(l);box['x']=min(box['x'],l['x']) if box['ls'][:-1] else l['x'];continue
        if k=='LABEL':
            if box is not None and not box['ls']: box['label']+=' '+l['text'];continue
            f_grp();f_code();f_fig();f_box();box={'label':l['text'],'ls':[],'x':l['x']};continue
        f_box()
        if k=='SMALL': f_grp();f_code();fig.append(l);continue
        if k!='CAP': f_fig() if fig else None
        if k=='BODY': f_code();grp.append(l)
        elif k=='BOX': f_code();grp.append(l)
        elif k=='CODE': f_grp();code.append(l) if (not code or l['y']-code[-1]['y']<18) else (f_code(),code.append(l))
        else:
            f_grp();f_code()
            if k=='H1N': pendnum=l['text']
            elif k=='H1': out.append({'k':'h1','n':pendnum,'t':l['text']});pendnum=''
            elif k=='H2': out.append({'k':'h2','t':l['text']})
            elif k=='H3': out.append({'k':'h3','t':l['text'].lstrip('■ \xa0')})
            elif k=='CAP':
                if l['text'].startswith('Figure'): f_fig(l['text'])
                else: pendtab=l['text']
            elif k=='TABLE':
                b,rows=l;out.append({'k':'table','cap':pendtab,'h':rows[0],'rows':rows[1:]});pendtab=None
    f_grp();f_code();f_fig();f_box()
    if pendnum: out.insert(0,{'k':'h1','n':pendnum,'t':''})
    return out
def allchars(s): return collections.Counter(re.sub(r'[^0-9A-Za-z]','',s))
def blocktext(bl):
    t=[]
    def runs(r): return ''.join(x[0] for x in r)
    for b in bl:
        k=b['k']
        if k in('h1',): t.append((b['n'] or '')+b['t'])
        elif k in('h2','h3','qlabel','alabel'): t.append(b['t'])
        elif k=='p': t.append(runs(b['r']))
        elif k=='list': t+= [(i.get('n','') or '')+runs(i['r']) for i in b['i']]
        elif k=='box': t.append(b['label']);t.append(blocktext(b['b']))
        elif k=='code': t.append(b['t'])
        elif k=='fig': t.append(b['cap'] or '');t+=b['t']
        elif k=='table': t.append(b['cap'] or '');t+=b['h'];[t.extend(r) for r in b['rows']]
    return ' '.join(t)
if __name__=='__main__':
    a,b=int(sys.argv[1]),int(sys.argv[2]);d=fitz.open(SRC);res={};bad=[]
    for pn in range(a,b+1):
        p=d[pn-1];bl=extract_page(p);res[pn]=bl
        src=p.get_text('text',clip=fitz.Rect(0,45,p.rect.width,800))
        c1,c2=allchars(src),allchars(blocktext(bl));diff=sum(((c1-c2)+(c2-c1)).values())
        if diff>0: bad.append((pn,diff,sum(c1.values())))
    json.dump(res,open(sys.argv[3],'w'),ensure_ascii=False,separators=(',',':'))
    print('pages',len(res),'mismatch pages',len(bad),bad[:15])
