"""Gera os mapas vetoriais do relatório a partir dos mapas HTML do estudo."""
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from reportlab.lib.colors import HexColor
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas

DESTINO = Path(__file__).resolve().parent
PASTA = DESTINO.parent
LARGURA = 16.6 * cm
ALTURA = 12.8 * cm
AZUL = "#144b63"
LARANJA = "#a94019"

def desenhar(area):
    html = (PASTA / f"mapa_{area}.html").read_text(encoding="utf-8")
    raiz = ET.fromstring(re.search(r"<svg\b.*?</svg>", html, re.S).group())
    _, _, largura, altura = map(float, raiz.get("viewBox").split())
    escala = min((LARGURA-28)/largura, (ALTURA-24)/altura)
    dx, dy = (LARGURA-largura*escala)/2, (ALTURA-altura*escala)/2
    pdf = canvas.Canvas(str(DESTINO / f"mapa_{area}_impressao.pdf"), pagesize=(LARGURA, ALTURA))
    pdf.setTitle(f"{area} - cobertura em 150 metros")
    def xy(x,y):
        return dx+float(x)*escala, ALTURA-dy-float(y)*escala

    pdf.setFillColor(HexColor("#f6f7f3"))
    pdf.setStrokeColor(HexColor("#c6cfc9"))
    pdf.roundRect(.5,.5,LARGURA-1,ALTURA-1,7,fill=1)
    contornos, marcadores, textos = [], [], []
    for el in raiz:
        item = el.tag.split("}")[-1]
        if item == "polyline":
            pts = [xy(*par.split(",")) for par in el.get("points").split()]
            caminho = pdf.beginPath()
            caminho.moveTo(*pts[0])
            for pt in pts[1:]:
                caminho.lineTo(*pt)
            cor = el.get("fill")
            pdf.setStrokeColor(HexColor(el.get("stroke")))
            pdf.setLineWidth(max(.45,float(el.get("stroke-width","1"))*escala))
            if cor != "none":
                pdf.setFillColor(HexColor(cor))
                caminho.close()
            pdf.drawPath(caminho, fill=int(cor!="none"))
        elif item == "circle":
            x,y = xy(el.get("cx"),el.get("cy"))
            cor = el.get("fill")
            if cor == "none":
                contornos.append((x,y))
            elif float(el.get("r")) > 3:
                id_estacao = el[0].text.split()[0].split("-")[1]
                marcadores.append((x,y,id_estacao))
            else:
                pdf.setFillColor(HexColor("#818d85"))
                pdf.circle(x,y,1.3,stroke=0,fill=1)
        elif item == "text":
            x,y = xy(float(el.get("x"))-8,float(el.get("y"))+7)
            textos.append((x,y,el.text.strip()))
    for x,y in contornos:
        pdf.setStrokeColor(HexColor(AZUL))
        pdf.setLineWidth(1)
        pdf.circle(x,y,4,stroke=1)
    for x,y,_ in marcadores:
        pdf.setFillColor(HexColor(LARANJA))
        pdf.circle(x,y,3,stroke=0,fill=1)

    ocupados = [(x-4,y-4,x+4,y+4) for x,y in contornos+[(x,y) for x,y,_ in marcadores]]
    for x,y,rotulo in textos+marcadores:
        w = pdf.stringWidth(rotulo,"Helvetica-Bold",8)+6
        offsets = [(7,6),(7,-13),(-w-7,6),(-w-7,-13),(7,16),(-w-7,16),(7,-23),(-w-7,-23)]
        for ox,oy in offsets:
            a,b=x+ox,y+oy
            caixa=(a,b,a+w,b+11)
            if a>=5 and b>=5 and a+w<=LARGURA-5 and b+11<=ALTURA-5 and not any(
                a<c2+1 and a+w>c0-1 and b<c3+1 and b+11>c1-1 for c0,c1,c2,c3 in ocupados
            ):
                break
        ocupados.append(caixa)
        cor = LARANJA if rotulo.startswith("J") else AZUL
        pdf.setStrokeColor(HexColor(cor))
        pdf.setLineWidth(.35)
        pdf.line(x,y,min(max(x,a),a+w),min(max(y,b),b+11))
        pdf.setFillColor(HexColor("#ffffff"))
        pdf.roundRect(a,b,w,11,2,stroke=0,fill=1)
        pdf.setFillColor(HexColor(cor))
        pdf.setFont("Helvetica-Bold",8)
        pdf.drawString(a+3,b+2.5,rotulo)

    pdf.setStrokeColor(HexColor(AZUL))
    pdf.setFillColor(HexColor(AZUL))
    pdf.setLineWidth(.8)
    pdf.setFont("Helvetica-Bold",8)
    pdf.drawCentredString(LARGURA-22,ALTURA-18,"N")
    pdf.line(LARGURA-22,ALTURA-22,LARGURA-22,ALTURA-39)
    pdf.line(LARGURA-26,ALTURA-28,LARGURA-22,ALTURA-22)
    pdf.line(LARGURA-18,ALTURA-28,LARGURA-22,ALTURA-22)
    x,y=17,16
    pdf.line(x,y,x+100*escala,y)
    for pos in (x,x+100*escala):
        pdf.line(pos,y-3,pos,y+3)
    pdf.drawString(x,y+6,"100 m")
    pdf.showPage()
    pdf.save()

if __name__ == "__main__":
    for area in ("C1","C2"):
        desenhar(area)

