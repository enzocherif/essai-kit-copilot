import subprocess,sys,tempfile,docx,openpyxl
from pathlib import Path
from docx.oxml import parse_xml
N='xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
S=Path(__file__).resolve().parent.parent/'kit/.github/eco/documents.py';d=Path(tempfile.mkdtemp())
def run(*a):
    r=subprocess.run([sys.executable,S,*map(str,a)],capture_output=True,text=True,encoding='utf-8');assert 'Traceback' not in r.stderr,r.stderr;return r.stdout+r.stderr
D=docx.Document();D.add_heading('Trames',1);p=D.add_paragraph('Debut ')
p._p.append(parse_xml(f'<w:del {N}><w:r><w:delText>SUPPRIME</w:delText></w:r></w:del>'));p._p.append(parse_xml(f'<w:ins {N}><w:r><w:t>INSERE</w:t></w:r></w:ins>'))
p.add_run('barre').font.strike=True
t=D.add_table(rows=4,cols=3)
for r,v in zip(t.rows,[['Byte','Bit','Name'],['7','0','Train ID bas'],['','1','Train ID haut'],['8','0','Etat|x']]):
    for c,x in zip(r.cells,v): c.text=x
t.cell(1,0).merge(t.cell(2,0));(d/'a/b').mkdir(parents=True);D.save(d/'a/b/map énergie.docx');(d/'a/b/map énergie.md').write_text('vieux')
W=openpyxl.Workbook();w=W.active;w.title='Map';[w.append(x) for x in(['Name','Address','Unit'],['Vitesse',12,None],['Train ID',None,'-'])];W.save(d/'map.xlsx');(d/'l.csv').write_bytes('Nom;Valeur\nÉtat;1\n'.encode('cp1252'))
(d/'vieux.doc').write_bytes(b'x');(d/'casse.docx').write_bytes(b'x')
o=run('preparer',d);print(o);assert 'DOUBLON' in o and 'A FAIRE' in o and 'RATE' in o
m=(d/'.documents/a/b/map énergie.docx.md').read_text(encoding='utf-8');print(m);assert 'INSERE' in m and 'SUPPRIME' not in m and '~~barre~~' in m and '| 7 | 1 | Train ID haut |' in m
print(run('chercher',d,'train','id'));assert 'Etat' in run('chercher',d,'etat') and 'Byte=8' in run('chercher',d,'etat')
assert 'Train ID bas' in run('lire',d,'energie','trames') and '0 documents' in run('lire',d,'zut','x') and 'Aucune difference' in run('comparer',d,'map énergie.docx','map énergie.docx')

import datetime
from openpyxl.styles import numbers
D=docx.Document();p=D.add_paragraph('Echelle 2');r=p.add_run('-7');r.font.superscript=True;p.add_run(' km, H');r=p.add_run('2');r.font.subscript=True;p.add_run('O ')
p._p.append(parse_xml(f'<w:r {N}><w:sym w:font="Symbol" w:char="F0B1"/></w:r>'));p.add_run('5');D.sections[0].header.paragraphs[0].text='REVISION C';e=Path(tempfile.mkdtemp());D.save(e/'x.docx')
W=openpyxl.Workbook();w=W.active;w.append(['Date','Heure','Prix','Calcul']);w.append([datetime.date(2026,9,14),datetime.datetime(2026,9,14,8,30),1234.5,'=1+1']);w['C2'].number_format='#,##0.00 "h"';h=W.create_sheet('Secret');h.append(['a','b']);h.sheet_state='hidden';W.save(e/'y.xlsx')
(e/'z.csv').write_text('Nom;Texte\nA;un, deux, trois, quatre\nB;x, y\n');(e/'u.csv').write_bytes('Nom\tÉtat\nA\t1\n'.encode('utf-16'));(e/'v.xls').write_bytes(b'');(e/'w.pptx').write_bytes(b'')
o=run('preparer',e);print(o);g=lambda n:(e/'.documents'/(n+'.md')).read_text(encoding='utf-8')
x=g('x.docx');assert '2^-7 km, H_2' in x and '±5' in x and 'REVISION C' in x,x
y=g('y.xlsx');assert '| 2026-09-14 | 2026-09-14 08:30:00 | 1234.5 |' in y and 'Secret (feuille cachee)' in y and '1 formules sans valeur' in o,y
assert '| A | un, deux, trois, quatre |' in g('z.csv') and '| Nom | État |' in g('u.csv') and o.count('A FAIRE')==2
print('tout passe')
