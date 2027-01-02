"""Les cas du relecteur exterieur (29 decembre 2026) : de petits documents ou un changement se perdait en silence, ou etait annonce a tort.

  python tests/essai_relecture.py [NOM...]
"""
import subprocess, sys, shutil, copy, tempfile
from pathlib import Path
import docx, openpyxl
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from openpyxl.styles import Font
from openpyxl.comments import Comment
R = Path(tempfile.mkdtemp()); CAS = {}
TOOL = Path(__file__).resolve().parent.parent / "kit/.github/eco/documents.py"
def cas(f): CAS[f.__name__] = f; return f
def D(p, *parts):
    """str = paragraphe, ('h',niveau,texte) = titre, list = tableau"""
    d = docx.Document()
    for x in parts:
        if isinstance(x, str): d.add_paragraph(x)
        elif isinstance(x, tuple): d.add_heading(x[2], x[1])
        else:
            t = d.add_table(0, len(x[0]))
            for r in x:
                c = t.add_row().cells
                for i, v in enumerate(r): c[i].text = str(v)
            d.add_paragraph("")
    d.save(p); return d
def X(p, rows, sheet="ICD", edit=None):
    w = openpyxl.Workbook(); s = w.active; s.title = sheet
    for r in rows: s.append(r)
    if edit: edit(s)
    w.save(p)
def paire(d, f, *a): f(d / "A.docx", *a[0]); f(d / "B.docx", *a[1])

T = [["Champ","Type","Taille"],["Vitesse","uint16","2"],["Position","uint16","2"],["Mode","uint8","1"],["Etat","uint8","1"]]
@cas
def ordre(d):  # deux champs permutes, offset implicite
    D(d/"A.docx", ("h",1,"Message Porte"), T); D(d/"B.docx", ("h",1,"Message Porte"), [T[0],T[2],T[1],*T[3:]])
@cas
def bandes(d):  # les intertitres Octet 0/1 changent de lignes
    h=["Bit","Champ","Description"]; b0,b1=["Octet 0"]*3,["Octet 1"]*3
    r=[[str(i),n,"x"] for i,n in enumerate(["Porte","Frein","Klaxon"])]; s=[["5","Alarme","y"],["6","Feu","y"]]
    D(d/"A.docx",("h",1,"Etat"),[h,b0,*r,b1,*s]); D(d/"B.docx",("h",1,"Etat"),[h,b0,*r[:2],b1,r[2],*s])
@cas
def deux_messages(d):  # meme section, un champ passe du message A au message B
    h=T[0]
    D(d/"A.docx",("h",1,"Messages"),"Message A :",[h,*T[1:4]],"Message B :",[h,T[4],["Cle","uint32","4"]])
    D(d/"B.docx",("h",1,"Messages"),"Message A :",[h,*T[1:3]],"Message B :",[h,T[3],T[4],["Cle","uint32","4"]])
@cas
def excel_titre(d):  # ligne de titre au-dessus de l'en-tete
    f=lambda a,b:[["ICD Portes","Rev B"],["Champ","Type","Octet","Echelle"],["Vitesse","uint16",a,b],["Mode","uint8",4,1],["Etat","uint8",5,1]]
    X(d/"A.xlsx",f(2,0.1)); X(d/"B.xlsx",f(3,0.5))
@cas
def excel_deux_tableaux(d):
    f=lambda a:[["Message","ID","Periode"],["Porte","0x10",100],["Frein","0x11",200],[],["Champ","Type","Octet","Echelle","Min","Max"],["Vitesse","uint16",0,a,0,100],["Mode","uint8",2,1,0,3]]
    X(d/"A.xlsx",f(0.1)); X(d/"B.xlsx",f(0.5))
@cas
def colonne_sans_titre(d):
    f=lambda a:[["Champ","Octet",""],["Vitesse","0",a],["Mode","2","enum"],["Etat","3","bool"]]
    D(d/"A.docx",f("LSB 0.1 km/h")); D(d/"B.docx",f("LSB 0.5 km/h"))
@cas
def ip(d):
    f=lambda a,v,n:[["Parametre","Valeur"],["Adresse TCMS",a],["Version protocole",v],["Taille max",n]]
    D(d/"A.docx",f("192.168.1.1","1.1","1,000 octets"),"Serveur en 10.0.0.1 port 5000."); D(d/"B.docx",f("192.168.1.10","1.10","1 octets"),"Serveur en 10.0.0.10 port 5000.")
@cas
def different_de(d):
    f=lambda s:[["Champ","Condition"],["Vitesse",f"valide si {s} 0"],["Mode","1"]]
    D(d/"A.docx",f("="),"Le message est emis si Mode = 0."); D(d/"B.docx",f("≠"),"Le message est emis si Mode ≠ 0.")
@cas
def moins(d):
    D(d/"A.docx","Temperature minimale : - 40 °C."); D(d/"B.docx","Temperature minimale : 40 °C.")
@cas
def casse(d):
    f=lambda n,u,k:[["Champ","Unite","Debit"],[n,u,k],["Mode","s","1"]]
    D(d/"A.docx",f("TrainId","mV","10 kb/s"),"La tension est en mV, debit 10 kb/s."); D(d/"B.docx",f("TrainID","MV","10 kB/s"),"La tension est en MV, debit 10 kB/s.")
@cas
def id_dans_titre(d):
    D(d/"A.docx",("h",1,"0x12 Etat des portes"),T,("h",1,"100 ms messages cycliques"),"Texte."); D(d/"B.docx",("h",1,"0x13 Etat des portes"),T,("h",1,"200 ms messages cycliques"),"Texte.")
@cas
def titre_vide(d):
    D(d/"A.docx",("h",1,"Messages"),"Liste :",("h",2,"Etat des portes"),("h",2,"Etat des freins")); D(d/"B.docx",("h",1,"Messages"),"Liste :",("h",2,"Etat des portes"),("h",2,"Commande klaxon"))
@cas
def halfword(d):
    f=lambda h:[[h,"Champ","Type"],["0","Vitesse","uint16"],["2","Mode","uint16"],["4","Etat","uint16"]]
    D(d/"A.docx",f("Byte offset")); D(d/"B.docx",f("Halfword"))
@cas
def exig_sans_entete(d):
    f=lambda x:(("h",1,"Exigences"),[["ID","Texte"],*[[f"SRS-{i:03}",f"Le systeme fait {i}."] for i in range(1,7)]],"Suite.",[["SRS-007",f"Timeout {x} ms"],["SRS-008","Le systeme fait 8."]])
    D(d/"A.docx",*f(100)); D(d/"B.docx",*f(500))
@cas
def exig_meme_sens(d):  # A et B IDENTIQUES
    r=[["ID","Texte","Comment","Remark"],*[[f"SRS-{i:03}",f"Texte {i}",f"com {i}",f"rem {i}"] for i in range(1,8)]]
    D(d/"A.docx",r); D(d/"B.docx",r)
@cas
def cadre(d):  # A et B IDENTIQUES
    r=("Intro.",[["Note : texte encadre"]],[["Bus"],["CAN"],["MVB"]]); D(d/"A.docx",*r); D(d/"B.docx",*r)
@cas
def points(d):
    (d/"A.txt").write_text("1 Liaison\nVitesse ........ 9600\nParite ........ 1\n"); (d/"B.txt").write_text("1 Liaison\nVitesse ........ 19200\nParite ........ 2\n")
@cas
def ligne_mots(d):
    h=["Champ","Type","Unite","Description"]; r=[["Vitesse","uint16","km/h","v"],["Mode","uint8","","m"]]
    D(d/"A.docx",[h,*r]); D(d/"B.docx",[h,*r,["Length","Byte","Bytes","Size"]])
@cas
def excel_barre(d):
    r=[["Champ","Type","Octet"],["Vitesse","uint16",0],["Mode","uint8",2],["Etat","uint8",3]]
    X(d/"A.xlsx",r)
    def e(s):
        for c in s[3]: c.font=Font(strike=True)
    X(d/"B.xlsx",r,edit=e)
@cas
def excel_commentaire(d):
    r=[["Champ","Type","Octet"],["Vitesse","uint16",0],["Mode","uint8",2]]
    X(d/"A.xlsx",r); X(d/"B.xlsx",r,edit=lambda s:setattr(s["B2"],"comment",Comment("ATTENTION little endian pour ce projet","x")))
@cas
def excel_format(d):
    r=[["Champ","Periode"],["Vitesse",100],["Mode",200]]
    def e(f):
        def g(s): s["B2"].number_format=f
        return g
    X(d/"A.xlsx",r,edit=e('0" ms"')); X(d/"B.xlsx",r,edit=e('0" s"'))
@cas
def matrice(d):
    h=["A","B","Sortie"]; D(d/"A.docx",[h,["0","0","0"],["0","1","0"],["1","1","1"]]); D(d/"B.docx",[h,["0","0","0"],["0","0","0"],["0","1","0"],["1","1","1"]])
@cas
def perime(d):
    D(d/"A.docx",T); D(d/"B.docx",T); return "modifie"
@cas
def dossiers(d):
    for x in "AB": (d/x).mkdir()
    D(d/"A/portes.docx",T); D(d/"B/portes.docx",T)
    (d/"A/freins.xlsx").write_bytes(b"PK casse"); (d/"B/freins.xlsx").write_bytes(b"PK casse 2"); (d/"A/bus.doc").write_bytes(b"x"); (d/"B/icd.xml").write_text("<a/>"); (d/"B/table.tsv").write_text("a\tb")
@cas
def dossiers_csv(d):
    for x in "AB": (d/x).mkdir()
    c=lambda *r:"\n".join(["Champ;Type;Octet",*r])+"\n"
    (d/"A/porte.csv").write_text(c("Ouverte;bool;0","Verrou;bool;1")); (d/"A/frein.csv").write_text(c("Pression;uint16;4"))
    (d/"B/porte.csv").write_text(c("Ouverte;bool;0")); (d/"B/frein.csv").write_text(c("Pression;uint16;4","Verrou;bool;1"))
@cas
def zone_texte(d):
    def f(p,v,tab):
        dd=docx.Document(); q=dd.add_paragraph("Avant"); r=q.add_run()._r
        pict=OxmlElement("w:pict"); tx=OxmlElement("w:txbxContent"); pict.append(tx)
        if tab:
            t=dd.add_table(2,2); 
            for i,z in enumerate(["Champ","Octet","Vitesse",v]): t.cell(i//2,i%2).text=z
            tx.append(t._tbl)
        e=OxmlElement("w:p"); rr=OxmlElement("w:r"); tt=OxmlElement("w:t"); tt.text="boite" if tab else "Timeout "+v; rr.append(tt); e.append(rr); tx.append(e); r.append(pict); dd.save(p)
    f(d/"A.docx","3",1); f(d/"B.docx","4",1)
@cas
def auto_numero(d):  # IDs par numerotation automatique ; cases a cocher anciennes
    def f(p,val):
        dd=docx.Document(); q=dd.add_paragraph("Option CRC : ")
        for k in ("begin","separate","end"):
            r=q.add_run()._r; c=OxmlElement("w:fldChar"); c.set(qn("w:fldCharType"),k)
            if k=="begin":
                ff=OxmlElement("w:ffData"); cb=OxmlElement("w:checkBox"); df=OxmlElement("w:checked"); df.set(qn("w:val"),val); cb.append(df); ff.append(cb); c.append(ff)
            r.append(c)
        dd.save(p)
    f(d/"A.docx","0"); f(d/"B.docx","1")
@cas
def imbrique(d):
    def f(p,v):
        dd=docx.Document(); t=dd.add_table(3,3)
        for i,z in enumerate(["Champ","Type","Description","Mode","uint8","","Etat","uint8","x"]): t.cell(i//3,i%3).text=z
        n=t.cell(1,2).add_table(3,2)
        for i,z in enumerate(["Valeur","Sens","0","Arret",v,"Marche"]): n.cell(i//2,i%2).text=z
        dd.save(p)
    f(d/"A.docx","1"); f(d/"B.docx","2")
@cas
def revision(d):
    D(d/"A.docx",T); D(d/"B.docx",T); dd=docx.Document(d/"B.docx"); tr=dd.tables[0].rows[2]._tr
    p=tr.get_or_add_trPr(); x=OxmlElement("w:del"); x.set(qn("w:id"),"1"); x.set(qn("w:author"),"a"); p.append(x)
    for r in list(tr.iter(qn("w:r"))):
        q=r.getparent(); e=OxmlElement("w:del"); e.set(qn("w:id"),"2"); e.set(qn("w:author"),"a"); q.replace(r,e); e.append(r)
        for t in r.iter(qn("w:t")): t.tag=qn("w:delText")
    dd.save(d/"B.docx")
@cas
def colonnes_inversees(d):
    D(d/"A.docx",T); D(d/"B.docx",[[r[2],r[0],r[1]] for r in T[:3]]+[["4","Mode","uint8"],["1","Etat","uint8"]])
@cas
def dupliquee(d):
    D(d/"A.docx",T); D(d/"B.docx",[*T,T[4]])
@cas
def sans_entete(d):
    D(d/"A.docx",T[1:]); D(d/"B.docx",[["Vitesse","uint16","4"],*T[2:]])
@cas
def fausses_alertes(d):  # rien ne change au fond
    f=lambda a:[["Champ","Min","Unite"],["Vitesse",a[0],a[1]],["Mode",a[2],"s"],["E",a[3],"s"]]
    D(d/"A.docx",f(["-5","µs","1 000","07"])); D(d/"B.docx",f(["−5","μs","1000","7"]))
@cas
def excel_titre_inconnu(d):
    f=lambda a:[["ICD Portes","Rev B"],["Signal","Bus","Gain","Defaut"],["Vitesse","MVB",a,"0"],["Mode","CAN",1,"1"],["Etat","CAN",1,"2"]]
    X(d/"A.xlsx",f(0.1)); X(d/"B.xlsx",f(0.5))
@cas
def message_0x(d):
    D(d/"A.docx",("h",1,"Message 0x12 Etat des portes"),T,("h",1,"0A1h Frein"),"Texte"); D(d/"B.docx",("h",1,"Message 0x13 Etat des portes"),T,("h",1,"0A2h Frein"),"Texte")
@cas
def fusion_excel(d):
    def f(n):
        rows=[["Octet","Bit","Champ"]]+[["",b,f"S{i}"] for i,b in enumerate([0,1,2,3,0,1])]
        def e(s): s["A2"]=0; s.cell(6,1).value=1; s.merge_cells("A2:A5"); s.merge_cells("A6:A7")
        if n: rows[2],rows[6]=["",1,"S5"],["",1,"S1"]
        return rows,"ICD",e
    X(d/"A.xlsx",*f(0)); X(d/"B.xlsx",*f(1))
@cas
def entete_une_ligne(d):  # fiche de message : cle/valeur sans ligne de donnees
    f=lambda a:[["Periode",a],["Port","0x100"],["Emetteur","TCMS"],["Taille","32"]]
    D(d/"A.docx",("h",1,"Porte"),f("100 ms")); D(d/"B.docx",("h",1,"Porte"),f("200 ms"))
@cas
def exig_valeurs(d):
    f=lambda a,b,c:[["ID","Texte"],*[[f"SRS-{i:03}",f"Le systeme fait {i}."] for i in range(1,7)],["SRS-007",a],["SRS-008",b],["SRS-009",c]]
    D(d/"A.docx",f("Plage de - 40 a 85","Adresse 10.0.0.1","si Etat = 1")); D(d/"B.docx",f("Plage de 40 a 85","Adresse 10.0.0.10","si Etat ≠ 1"))
@cas
def exig_deplacee(d):
    f=lambda n:(("h",1,"Mode nominal"),[["ID","Texte"],*[[f"SRS-{i:03}",f"Fait {i}."] for i in range(1,7+n)]],("h",1,"Mode degrade"),[["ID","Texte"],*[[f"SRS-{i:03}",f"Fait {i}."] for i in range(7+n,10)]])
    D(d/"A.docx",*f(0)); D(d/"B.docx",*f(1))
@cas
def equation(d):
    from docx.oxml import parse_xml
    m='xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'; r=lambda t:f"<m:r><m:t>{t}</m:t></m:r>"
    def f(p,x):
        dd=docx.Document(); q=dd.add_paragraph("LSB = "); q._p.append(parse_xml(f"<m:oMath {m}>{x}</m:oMath>")); dd.save(p)
    f(d/"A.docx",f"<m:f><m:num>{r(1)}</m:num><m:den>{r(28)}</m:den></m:f>"); f(d/"B.docx",f"<m:sSup><m:e>{r(12)}</m:e><m:sup>{r(8)}</m:sup></m:sSup>")
@cas
def ids_numerotes(d):  # colonne ID en liste numerotee automatique
    def f(p,n):
        dd=docx.Document(); t=dd.add_table(1,2); t.cell(0,0).text="N°"; t.cell(0,1).text="Champ"
        for x in n:
            c=t.add_row().cells; c[0].paragraphs[0].style="List Number"; c[1].text=x
        dd.save(p)
    f(d/"A.docx",["Vitesse","Mode","Etat"]); f(d/"B.docx",["Mode","Vitesse","Etat"])
@cas
def bits_dupliques(d):  # reserve deplace
    f=lambda r:[["Champ","Taille","Remarque"],*r]
    D(d/"A.docx",f([["Porte","1",""],["Reserved","",""],["Frein","1",""]])); D(d/"B.docx",f([["Porte","1",""],["Reserved","",""],["Reserved","",""],["Frein","1",""]]))
def P(p,pages,rot=None,img=False,tab=None):
    from reportlab.pdfgen.canvas import Canvas
    c=Canvas(str(p),pagesize=(595,842))
    for n,ls in enumerate(pages):
        y=800
        for l in ls: c.setFont("Helvetica-Bold" if y==800 else "Helvetica",11); c.drawString(60,y,l); y-=20
        if tab:
            y0=600
            for i,row in enumerate(tab):
                for j,v in enumerate(row): c.rect(60+j*130,y0-i*20,130,20); c.drawString(64+j*130,y0-i*20+6,v)
        if rot: c.saveState(); c.translate(50,400); c.rotate(90); c.drawString(0,0,rot); c.restoreState()
        if img: 
            c.rect(300,300,100,60); 
            from PIL import Image; q=p.parent.parent/("img_"+p.stem+".png"); Image.new("RGB",(80,40),img).save(q); c.drawImage(str(q),300,200)
        c.showPage()
    c.save()
@cas
def pdf_titre_par_page(d):  # un message par page, meme texte en haut hormis le numero ; sens inverse dans B
    b=[[f"Periode {k}00 ms","Texte %d"%k] for k in range(1,7)]
    P(d/"A.pdf",[[f"Telegramme {100+i}",*x] for i,x in enumerate(b)])
    P(d/"B.pdf",[[f"Telegramme {100+i}" if i<4 else f"Telegramme {200+i}",*x] for i,x in enumerate(b)])
@cas
def pdf_haut_repete(d):  # la phrase identique en haut de 3 pages sur 6 : retiree puis notee une fois
    P(d/"A.pdf",[[f"3.{i} Message {'ABCDEF'[i]}","Periode : 100 ms",f"Texte {i}"] for i in range(6)])
    P(d/"B.pdf",[[f"3.{i} Message {'ABCDEF'[i]}",*(["Periode : 100 ms"] if i!=3 else []),f"Texte {i}"] for i in range(6)])
@cas
def pdf_fiches(d):  # une fiche de message par page, Periode en haut ; dans B la page 4 n'a plus de periode
    f=lambda k:[[f"3.{i+1} Message {'ABCDEF'[i]}",f"Identifiant : {100+i}",*(["Periode : 100 ms"] if i!=k else [])] for i in range(6)]
    P(d/"A.pdf",f(9),tab=[["Champ","Octet","Type"],["Vitesse","0","uint16"],["Mode","2","uint8"]]); P(d/"B.pdf",f(3),tab=[["Champ","Octet","Type"],["Vitesse","0","uint16"],["Mode","2","uint8"]])
@cas
def pdf_couche(d):
    P(d/"A.pdf",[["1.1 Trame","Texte"]],rot="Octet 1"); P(d/"B.pdf",[["1.1 Trame","Texte"]],rot="Octet 2")
@cas
def pdf_image(d):
    P(d/"A.pdf",[["1.1 Trame","Texte"]],img="red"); P(d/"B.pdf",[["1.1 Trame","Texte"]],img="blue")
@cas
def nom_espaces(d):
    (d/"Projet Été").mkdir(); (d/"Générique").mkdir()
    D(d/"A.docx",T); D(d/"B.docx",[*T[:4],["État","uint8","2"]]); shutil.copy(d/"A.docx",d/"Générique/ICD été v1.docx"); shutil.copy(d/"B.docx",d/"Projet Été/ICD été v1.docx")
    return None
@cas
def pdf_barre(d):
    from reportlab.pdfgen.canvas import Canvas
    for n in "AB":
        c=Canvas(str(d/(n+".pdf"))); c.drawString(60,700,"Le champ Mode vaut 3"); c.drawString(60,300,"fin")
        if n=="B": c.line(60,703,170,703)
        c.save()
@cas
def fichier_supprime(d):  # B relu apres modification sans relancer preparer : voir perime ; ici un .docx rendu illisible
    for x in "AB": (d/x).mkdir(); D(d/x/"p.docx",T)
    D(d/"A/q.docx",("h",1,"Frein"),"Texte"); (d/"B/q.docx").write_bytes(b"verrou")
@cas
def excel_etroit_puis_large(d):
    f=lambda a:[["Message","ID","Periode"],*[[f"M{i}",f"0x{i}",100] for i in range(8)],[],["Champ","Type","Octet","Echelle","Min"],["Vitesse","uint16",0,a,0],["Mode","uint8",2,1,0]]
    X(d/"A.xlsx",f(0.1)); X(d/"B.xlsx",f(0.5))

@cas
def pdf_valeurs_empilees(d):
    """« 0 » et « 1 » l'un sous l'autre dans une seule cellule, comme dans les documents ERTMS."""
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Table
    from reportlab.lib.styles import getSampleStyleSheet
    for n, last in (("A", "Commanded"), ("B", "Applied")):
        t = Table([["Name", "Value", "Meaning"], ["Special/reserved\nvalue", "0\n1", f"Not commanded\n{last}"]], colWidths=[120, 14 * 3, 200])
        t.setStyle([("GRID", (0, 0), (-1, -1), .5, colors.black)])
        SimpleDocTemplate(str(d / f"{n}.pdf")).build([Paragraph("1.1 Brake", getSampleStyleSheet()["Heading1"]), t])


@cas
def pdf_ligne_ouverte(d):
    """Un tableau coupe par la page, sans bord en bas ni en haut, comme dans les documents ERTMS : la derniere ligne ne doit pas sortir du tableau."""
    from reportlab.pdfgen.canvas import Canvas
    for n, late in (("A", "SPEED"), ("B", "SPEED LIMIT")):
        c = Canvas(str(d / f"{n}.pdf"))
        c.setFont("Helvetica-Bold", 14); c.drawString(60, 780, "1.1 Messages"); c.setFont("Helvetica", 10)
        for rows, top, closed in (([("NID", "MESSAGE"), ("18", "START"), ("19", "STOP"), ("20", late)], 740, "haut"), ([("21", "SYMBOL"), ("22", "SOUND"), ("23", "STATUS")], 760, "bas")):
            for k, (a, b) in enumerate(rows):
                y = top - 24 * k
                c.drawString(70, y - 16, a); c.drawString(170, y - 16, b)
                [c.line(x, y, x, y - 24) for x in (60, 160, 400)]
                if k or closed == "haut":
                    c.line(60, y, 400, y)
            if closed == "bas":
                c.line(60, top - 24 * len(rows), 400, top - 24 * len(rows))
            c.showPage(); c.setFont("Helvetica", 10)
        c.save()


# ce que le rapport doit contenir ; « - » devant : ce qu'il ne doit pas contenir
WANT = {
    "ordre": ["ORDRE", "Vitesse"], "bandes": ["Octet 0 -> Octet 1"], "deux_messages": ["ABSENT DE B   Champ=Mode", "AJOUTE   Champ=Mode"], "excel_titre": ["Octet : 2 -> 3", "0.1 -> 0.5"], "excel_deux_tableaux": ["0.1 -> 0.5"],
    "colonne_sans_titre": ["LSB 0.1 km/h -> LSB 0.5 km/h"], "ip": ["192.168.1.1 -> 192.168.1.10", "1,000 octets -> 1 octets", "1.1 et 1.10", "10.0.0.10"], "different_de": ["= 0 -> valide si ≠ 0", "Mode ≠ 0"], "moins": ["- 40 °C"],
    "casse": ["TrainId -> TrainID", "mV -> MV", "10 kb/s -> 10 kB/s"], "id_dans_titre": ["200 ms", "0x13"], "titre_vide": ["Etat des freins", "Commande klaxon"], "halfword": ["Halfword"], "exig_sans_entete": ["Timeout 100 ms -> Timeout 500 ms", "8 dans A, 8 dans B"],
    "exig_meme_sens": ["Aucune difference trouvee"], "cadre": ["Aucune difference trouvee", "-SANS EQUIVALENT dans"], "points": ["19200"], "ligne_mots": ["AJOUTE   Champ=Length"], "excel_barre": ["~~Mode~~"], "excel_commentaire": ["des commentaires, non lus"], "excel_format": ["100 ms -> 100 s"],
    "matrice": ["AJOUTE   A=0"], "perime": ["ABSENT DE B   Champ=Mode"], "dossiers": ["bus.doc NON LU", "icd.xml NON LU"], "dossiers_csv": ["AJOUTE   Champ=Verrou", "ABSENT DE B   Champ=Verrou"], "zone_texte": ["Vitesse , 4"], "auto_numero": ["[ ] » -> « Option CRC : [x]"], "revision": ["ABSENT DE B   Champ=Position"],
    "excel_titre_inconnu": ["0.1 -> 0.5"], "message_0x": ["0x12 Etat des portes -> Message 0x13", "0A2h"], "fusion_excel": ["ORDRE"], "entete_une_ligne": ["100 ms -> 200 ms"], "exig_valeurs": ["- 40 a 85 -> Plage de 40", "10.0.0.10", "≠ 1"], "exig_deplacee": ["DEPLACE  SRS-007"], "equation": ["(1)/(28)", "12^8"],
    "ids_numerotes": ["ORDRE", "numeros automatiques"], "bits_dupliques": ["AJOUTE   Champ=Reserved"], "pdf_titre_par_page": ["Telegramme 104 » -> « Telegramme 204"], "pdf_haut_repete": ["Periode : 100 ms » -> « (rien)", "-Texte 3"], "pdf_fiches": ["Periode : 100 ms » -> « (rien)"], "pdf_couche": ["texte couche non lu"],
    "pdf_ligne_ouverte": ["SPEED -> SPEED LIMIT", "Compares : 1 tableaux. Sans equivalent dans l'autre document : 0 de A, 0 de B"], "pdf_valeurs_empilees": ["ABSENT DE B   Value=1, Meaning=Commanded", "AJOUTE   Value=1, Meaning=Applied"], "pdf_image": ["images non lues"], "fichier_supprime": ["q.docx NON LU"], "excel_etroit_puis_large": ["0.1 -> 0.5"], "nom_espaces": ["1 -> 2"], "dupliquee": ["AJOUTE   Champ=Etat"],
}


def run(n):
    d = R / n
    d.mkdir(parents=True)
    r = CAS[n](d)
    go = lambda *a: subprocess.run([sys.executable, "-X", "utf8", str(TOOL), *map(str, a)], capture_output=True, text=True, encoding="utf-8")
    first = go("preparer", d)
    if r:
        D(d / "B.docx", T[:3])
    ab = ("A", "B") if (d / "A").is_dir() else [next(x.name for x in d.iterdir() if x.stem == s and x.is_file()) for s in "AB"]
    done = go("comparer", d, *ab)
    bad = [w for w in WANT.get(n, []) if (w[1:] in done.stdout) if w[0] == "-" and w[1:2] != " "] + [w for w in WANT.get(n, []) if not (w[0] == "-" and w[1:2] != " ") and w not in done.stdout]
    if bad or done.stderr or first.stderr:
        print(f"RATE {n} : il manque {bad}\n{done.stdout}{done.stderr[-800:]}{first.stderr[-800:]}")
    return not bad and not done.stderr and not first.stderr


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        import reportlab, PIL, pdfplumber
        names = list(CAS)
    except ImportError:
        names = [n for n in CAS if not n.startswith("pdf_")]
    good = [run(n) for n in sys.argv[1:] or names]
    shutil.rmtree(R, ignore_errors=True)
    print(f"{sum(good)} cas sur {len(good)}")
    sys.exit(not all(good))
