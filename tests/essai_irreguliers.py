"""Faux ICD irreguliers : chaque document a sa mise en page. On compte les changements trouves, manques, et les fausses alertes."""
import copy,random,subprocess,sys,tempfile,re,collections
from pathlib import Path
import docx
S=Path(__file__).resolve().parent.parent/'kit/.github/eco/documents.py'
FR=["Octet","Bit","Longueur","Champ","Type","Échelle","Description"];EN=["Byte Offset","Bits","Size","Signal Name","Data type","Resolution","Comment"]
NOTE={"fr":["Etat de l'equipement","Valeur mesuree","Zero si inconnu","Mis a jour a chaque cycle"],"en":["State of the equipment","Measured value","Zero when unknown","Updated each cycle"]}
W=["mode","state","level","zone","track","volt","amp","temp","count","fault","prio","seq","dist","pos","limit","time","axle","platform","version","ack","valid","source"]
def model(r,n=40):
    M=[]
    for m in range(n):
        at,F=0,[]
        for w in r.sample(W,r.randint(5,12)):
            size=r.choice([1,2,3,4,8,16,16,24]);at=at if size<8 and at%8+size<=8 else -(-at//8)*8
            F.append(dict(o=at//8,b=at%8,n=size,name=f"{w}_{m}",t="uint",s=r.choice([1,1,.1,.5]),d=r.randrange(4)));at+=size
        F.append(dict(o=-(-at//8),b=0,n=1,name="spare",t="-",s=1,d=0));F.append(dict(o=-(-at//8),b=1,n=1,name="spare",t="-",s=1,d=0))
        M.append(dict(id=0x20+m,name=f"{r.choice(['Status','Command','Report','Alarm'])} {W[m%len(W)]} {m}",F=F))
    return M
def change(M,r):
    N=copy.deepcopy(M);T=[];pool=list(range(len(N)));r.shuffle(pool)
    def take():
        m=N[pool.pop()];return m,r.choice([f for f in m['F'] if f['name']!='spare'])
    for k in range(2): m,_=take();f=next(f for f in m['F'] if f['name']=='spare');f['name']=f"new_{k}";f['t']='bool';T.append(f"new_{k}")
    for k in range(3): m,f=take();f['o']+=40+k;T.append(f['name'])
    for k in range(2): m,f=take();f['s']=.25;T.append(f['name'])
    for k in range(2): m,f=take();f['n']+=1;T.append(f['name'])
    m,f=take();m['F'].remove(f);T.append(f['name'])
    m,f=take();m['id']=0xE1;T.append('0xE1')
    m,_=take();m['old']=m['name'];m['name']='Totally Different Title';T.append('RENOMME')
    m,f=take();m['extra']=f"The field {f['name']} is invalid when speed exceeds 137 km/h.";T.append('137')
    N.append(dict(id=0xE2,name='Evacuation status',F=[dict(o=0,b=0,n=8,name='phase_x',t='uint',s=1,d=0),dict(o=1,b=0,n=8,name='people_x',t='uint',s=1,d=0),dict(o=2,b=0,n=8,name='exit_x',t='uint',s=1,d=0)]));T.append('Evacuation status')
    return N,T
def render(M,path,r,style):
    d=docx.Document();lang=style['lang'];H=list(FR if lang=='fr' else EN)
    d.add_heading('Interface',0);d.add_heading('1 '+('Generalites' if lang=='fr' else 'General'),1);d.add_paragraph('Bit 0 = MSB.')
    d.add_heading('2 Messages',1)
    for i,m in enumerate(M,1):
        d.add_heading(f"2.{i} "+(f"Message 0x{m['id']:02X} - " if style['idtitle'] else '')+m['name'],2)
        if style['idtext']: d.add_paragraph(('Le numero de ce message est ' if lang=='fr' else 'The identifier of this message is ')+f"0x{m['id']:02X}.")
        if m.get('extra'): d.add_paragraph(m['extra'])
        if style['sub']: d.add_heading(f"2.{i}.1 "+('Format des donnees' if lang=='fr' else 'Format des donnees'),3)
        def row(f):
            o=f"0x{f['o']:02X}" if style['hex'] else str(f['o']);b=f"{f['b']}{style['dash']}{f['b']+f['n']-1}" if style['range'] and f['n']>1 else str(f['b'])
            s=('-' if f['s']==1 else str(f['s']).replace('.',',' if lang=='fr' else '.')) 
            return [o,b,str(f['n']),f['name'] if f['name']!='spare' else ('Réservé' if lang=='fr' else 'Spare'),f['t'],s,NOTE[lang][f['d']]]
        rows=[row(f) for f in m['F']];cols=list(range(7))
        if style['drop']: cols=[0,1,2,3,5,6]
        if style['shuffle']: cols=cols[3:4]+cols[:3]+cols[4:]
        chunks=[rows]
        if style['split'] and len(rows)>6: chunks=[rows[:4],rows[4:]]
        for c,part in enumerate(chunks):
            if c: d.add_paragraph('(suite)' if lang=='fr' else '(continued)')
            two=style['two'];t=d.add_table(rows=(2 if two else 1)+len(part),cols=len(cols));t.style='Table Grid'
            body=[[H[k] for k in cols]]+[[p[k] for k in cols] for p in part]
            for q,line in enumerate(body):
                for cell,x in zip(t.rows[q+(1 if two else 0)].cells,line): cell.text=x
            if two:
                at=[cols.index(k) for k in (0,1,2)]
                for z in range(len(cols)):
                    if z not in at: t.cell(0,z).merge(t.cell(1,z)).text=H[cols[z]]
                t.cell(0,min(at)).merge(t.cell(0,max(at))).text='Position'
            if style['band'] and not c and len(part)>5:
                new=t.add_row();new.cells[0].merge(new.cells[-1]).text='Donnees propres au message';t._tbl.insert(t._tbl.index(t.rows[4 if two else 3]._tr),new._tr)
            if style['repeat'] and len(part)>7:
                new=t.add_row()
                for cell,k in zip(new.cells,cols): cell.text=H[k]
                t._tbl.insert(t._tbl.index(t.rows[6]._tr),new._tr)
        d.add_paragraph(NOTE[lang][0]+'.')
    path.parent.mkdir(parents=True,exist_ok=True);d.save(path)
def style(r,lang,like=None):
    z=dict(lang=lang,**{k:r.random()<.5 for k in('idtitle','hex','split','two','band','repeat','shuffle','drop')},dash=r.choice(['..','-',' à ' if lang=='fr' else ' to ']));z['idtext']=True;z['sub']=r.random()<.5;z['range']=r.random()<.5
    if like: z['range'],z['sub']=like['range'],like['sub']
    return z
def run(*a):
    q=subprocess.run([sys.executable,'-X','utf8',S,*map(str,a)],capture_output=True,text=True,encoding='utf-8');assert 'Traceback' not in q.stderr,q.stderr;return q.stdout+q.stderr
tot=collections.Counter();same=sys.argv[2]=='meme'
for seed in range(int(sys.argv[1])):
    r=random.Random(seed);A=model(r);B,T=change(A,r);sa=style(r,'fr');sb=style(r,'fr' if same else r.choice(['fr','en']),sa)
    d=Path(tempfile.mkdtemp());cut=len(B)//2
    render(A[:20],d/'gen/a.docx',r,sa);render(A[20:],d/'gen/sous/b.docx',r,sa);render(B[:cut],d/'projet/docs/c.docx',r,sb);render(B[cut:],d/'projet/docs/d.docx',r,sb)
    run('preparer',d);c=run('comparer',d,'gen','projet')
    main=c.split('\nPhrases modifiees')[0].split('\nDescriptions reform')[0]
    miss=[t for t in T if t not in c]
    L=[l for l in re.findall(r'^  - .*',main,re.M) if 'COLONNES' not in l and 'Donnees propres' not in l]
    false=[l for l in L if not any(t in l for t in T)]
    tot['trouves']+=len(T)-len(miss);tot['total']+=len(T);tot['fausses']+=len(false);tot['tokens']+=len(c)//3.6;tot['n']+=1
    if (miss or false) and tot['montres']<4: tot['montres']+=1;print(seed,sa,sb,'\n  MANQUE',miss,'\n  FAUSSES',len(false),*false[:6],sep='\n   ')
print(dict(tot))
assert tot['trouves']==tot['total'] and tot['fausses']<=2*tot['n']
