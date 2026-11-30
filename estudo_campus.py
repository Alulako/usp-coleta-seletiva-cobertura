"""Reproduzir a instância cartográfica. Execute: python estudo_campus.py"""
from pathlib import Path
from collections import defaultdict
from heapq import heappush, heappop
from itertools import combinations
import csv
import math
import time
import xml.etree.ElementTree as ET
from html import escape
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp

PASTA = Path(__file__).resolve().parent
# Identificadores dos edifícios (ways do OpenStreetMap). A ordem define D01, D02, ...
# O Bandejão da Área 1 (45190436) entrou por último para manter a numeração anterior.
PREDIOS = {
    "C1": [45190435, 45190442, 45190444, 45190452, 51782619, 51844355,
           51844369, 51844375, 51844390, 51846265, 51846271, 51846274,
           51846282, 662789459, 45190436],
    "C2": [97570177, 97570190, 97570206, 97570211, 97570237, 97570240,
           97570262, 240827238],
}
RAIOS = [50, 100, 150, 200, 250]
TIPOS = {"footway","steps","pedestrian","path","living_street","residential","service","unclassified","tertiary"}
VEDADO = {"no", "private", "customers", "military"}

def menor_caminho(rede, origem):
    d, anterior = {origem: 0.0}, {}
    fila = [(0.0, origem)]
    while fila:
        custo, u = heappop(fila)
        if custo != d[u]:
            continue
        for v, peso in rede[u].items():
            novo = custo + peso
            if novo < d.get(v, math.inf):
                d[v], anterior[v] = novo, u
                heappush(fila, (novo, v))
    return d, anterior

def caminho(anterior, destino):
    nos = [destino]
    while nos[-1] in anterior:
        nos.append(anterior[nos[-1]])
    return nos[::-1]

def gravar(nome, linhas):
    with (PASTA/nome).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerows(linhas)

def tags(e):
    return {t.get("k"): t.get("v") for t in e.findall("tag")}

def carregar(area):
    root = ET.parse(PASTA/f"{area}.osm")
    coords, bloqueados = {}, set()
    for e in root.findall("node"):
        i = int(e.get("id"))
        coords[i] = float(e.get("lon")), float(e.get("lat"))
        t = tags(e)
        if t.get("foot", t.get("access")) in VEDADO or t.get("barrier") in {"wall","fence","retaining_wall"}:
            bloqueados.add(i)
    # Projeção equiretangular local em metros, com origem próxima dos dois campi.
    xy = {i: (math.radians(lon+47.9)*6371008.8*math.cos(math.radians(22)),
              math.radians(lat+22)*6371008.8) for i,(lon,lat) in coords.items()}
    rede, predios, desenhos = defaultdict(dict), {}, []
    for e in root.findall("way"):
        t = tags(e)
        nos = [int(n.get("ref")) for n in e.findall("nd")]
        if int(e.get("id")) in PREDIOS[area]:
            predios[int(e.get("id"))] = t["name"], nos
        tipo = t.get("highway")
        if (tipo not in TIPOS or t.get("foot", t.get("access")) in VEDADO
                or t.get("area") == "yes" or t.get("indoor") == "yes" or t.get("service") == "driveway"):
            continue
        for u,v in zip(nos,nos[1:]):
            if u in bloqueados or v in bloqueados: continue
            peso = math.dist(xy[u], xy[v])
            rede[u][v] = rede[v][u] = peso
            desenhos.append((u,v))
    return coords,xy,rede,predios,desenhos

def perimetro(p,vertices):
    melhor = math.inf
    for a,b in zip(vertices,vertices[1:]):
        dx,dy = b[0]-a[0], b[1]-a[1]
        t = ((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy) if dx or dy else 0
        t = max(0,min(1,t))
        melhor = min(melhor, math.dist(p,(a[0]+t*dx,a[1]+t*dy)))
    return melhor

def cobre_tudo(a, locais):
    return a[:, list(locais)].any(axis=1).all()

def exato(a, repeticoes=20):
    """Modelo (1)-(3) no HiGHS. Devolve locais, nós de branch-and-bound e tempo mediano (ms)."""
    n = a.shape[1]
    tempos = []
    for _ in range(repeticoes):
        inicio = time.perf_counter()
        sol = milp(np.ones(n), integrality=np.ones(n), bounds=Bounds(0, 1),
                   constraints=LinearConstraint(a.astype(float), 1, np.inf),
                   options={"mip_rel_gap": 0})
        tempos.append(time.perf_counter() - inicio)
    if sol.status != 0:
        raise RuntimeError(sol.message)
    locais = np.flatnonzero(sol.x > .5).tolist()
    assert cobre_tudo(a, locais) and abs(len(locais) - sol.fun) < 1e-6
    return locais, sol.mip_node_count, 1000 * float(np.median(tempos))

def relaxacao_linear(a):
    """Troca x_j em {0,1} por 0 <= x_j <= 1. O valor é um limitante inferior (dual) do mínimo."""
    n = a.shape[1]
    sol = linprog(np.ones(n), A_ub=-a.astype(float), b_ub=-np.ones(len(a)),
                  bounds=(0, 1), method="highs")
    if sol.status != 0:
        raise RuntimeError(sol.message)
    return sol.fun

def guloso(a):
    """Heurística construtiva gulosa seguida de uma fase de melhoria (retirar estações redundantes)."""
    restantes = np.ones(len(a), dtype=bool)
    g = []
    while restantes.any():
        j = int(np.argmax(a[restantes].sum(axis=0)))  # empate: menor índice de coluna
        g.append(j)
        restantes &= ~a[:, j]
    for j in reversed(g.copy()):
        teste = [k for k in g if k != j]
        if cobre_tudo(a, teste):
            g = teste
    assert cobre_tudo(a, g)
    return g

def resolver(dist, raio):
    a = dist <= raio
    locais, nos, tempo_ms = exato(a)
    g = guloso(a)
    limitante = relaxacao_linear(a)
    # Limitante dual (relaxação) <= ótimo <= limitante primal (guloso).
    assert math.ceil(limitante - 1e-9) <= len(locais) <= len(g)
    certificado = math.ceil(limitante - 1e-9) == len(g)
    folga = float(np.min(np.abs(dist - raio)))
    return locais, g, limitante, nos, tempo_ms, certificado, folga

def executar():
    pontos = [["area","id","papel","referencia","via_predio_osm","no_rede_osm","latitude","longitude","afastamento_perimetro_m"]]
    resumo = [["area","raio_m","estacoes_otimas","estacoes_guloso","relaxacao_linear","nos_branch_and_bound",
               "tempo_highs_ms","otimo_certificado","max_caminhada_m","media_caminhada_m","locais_otimos","locais_guloso"]]
    menor_folga = math.inf
    atribuicoes = [["area","raio_m","demanda","estacao","distancia_m","sequencia_nos_osm"]]
    mapas = {}
    for area,ids in PREDIOS.items():
        coords,xy,rede,predios,tracos = carregar(area)
        # Componente conexa principal do recorte, para comparar acessos na mesma rede.
        livres = set(rede)
        principal = set()
        while livres:
            comp = set(menor_caminho(rede,min(livres))[0])
            if len(comp)>len(principal): principal=comp
            livres -= comp
        anchors, nomes, demids, pred_shapes = [], [], [], []
        for idx,pid in enumerate(ids,1):
            nome,nos = predios[pid]
            vertices = [xy[i] for i in nos]
            # O primeiro vértice do contorno limita a busca sem eliminar o nó mais próximo.
            proximos = sorted(principal,key=lambda i: (math.dist(xy[i],vertices[0]),i))
            alcance = math.dist(xy[proximos[0]],vertices[0])+2*max(math.dist(vertices[0],v) for v in vertices)+1
            possiveis = [i for i in proximos if math.dist(xy[i],vertices[0]) <= alcance]
            gap,node = min((perimetro(xy[i],vertices),i) for i in possiveis)
            did=f"{area}-D{idx:02}"
            anchors.append(node); nomes.append(nome); demids.append(did);pred_shapes.append(nos)
            lon,lat=coords[node]
            pontos.append([area,did,"demanda",nome,pid,node,lat,lon,round(gap,1)])
        candidatos=list(dict.fromkeys(anchors))
        refs=["Entorno de "+" / ".join(n for n,v in zip(nomes,anchors) if v==j) for j in candidatos]
        rotas=[menor_caminho(rede,n) for n in anchors]
        # Alternativas intermediárias entre demandas vizinhas (até 300 m pela rede).
        for i,k in combinations(range(len(anchors)),2):
            d,prev=rotas[i]
            total=d[anchors[k]]
            if 60 <= total <= 300:
                rota=caminho(prev,anchors[k])
                node=min(rota,key=lambda j: abs(d[j]-total/2))
                if min(math.dist(xy[node],xy[j]) for j in candidatos)>=25:
                    candidatos.append(node)
                    refs.append(f"Percurso entre {demids[i]} e {demids[k]}")
        cids=[f"{area}-J{j:02}" for j in range(1,len(candidatos)+1)]
        for cid,node,ref in zip(cids,candidatos,refs):
            lon,lat=coords[node]
            pontos.append([area,cid,"candidato",ref,"",node,lat,lon,""])
        dist=np.array([[d[n] for n in candidatos] for d,_ in rotas])
        gravar(f"distancias_{area}.csv",[["demanda / candidato (m)",*cids]]+
               [[did,*np.round(row,2)] for did,row in zip(demids,dist)])
        anterior=len(candidatos)
        for r in RAIOS:
            js,g,lp,nos,tempo_ms,certificado,folga=resolver(dist,r)
            menor_folga=min(menor_folga,folga)
            assert len(js)<=anterior
            anterior=len(js)
            atrib=[min(js,key=lambda j:(dist[i,j],j)) for i in range(len(anchors))]
            caminhadas=[dist[i,j] for i,j in enumerate(atrib)]
            resumo.append([area,r,len(js),len(g),round(lp,3),nos,round(tempo_ms,2),"sim" if certificado else "nao",
                           round(max(caminhadas),1),round(float(np.mean(caminhadas)),1),
                           ", ".join(cids[j] for j in js),", ".join(cids[j] for j in g)])
            for i,j in enumerate(atrib):
                path=caminho(rotas[i][1],candidatos[j])
                assert path[0]==anchors[i] and abs(sum(rede[u][v] for u,v in zip(path,path[1:]))-dist[i,j])<1e-6
                atribuicoes.append([area,r,demids[i],cids[j],round(dist[i,j],2)," ".join(map(str,path))])
            if r==150:
                mapas[area]=(xy,tracos,pred_shapes,anchors,candidatos,demids,cids,js,nomes,refs,
                             [caminho(rotas[i][1],candidatos[j]) for i,j in enumerate(atrib)])
    gravar("pontos.csv",pontos);gravar("cenarios.csv",resumo);gravar("percursos.csv",atribuicoes)
    for area,items in mapas.items(): mapa(area,*items)
    print("area R(m) otimo guloso relaxacao nos_BB tempo_ms certificado max_m media_m")
    for row in resumo[1:]:print(*row[:10])
    # As matrizes salvas têm 2 casas decimais; com folga >= 0,005 m o arredondamento não muda a_ij.
    print(f"Menor folga |d_ij - R| entre todos os cenários: {menor_folga:.3f} m")
    assert menor_folga >= 0.005

def mapa(area,xy,tracos,predios,demandas,candidatos,dids,cids,js,nomes,refs,rotas):
    pts=[xy[n] for pol in predios for n in pol]+[xy[n] for path in rotas for n in path]+[xy[n] for n in candidatos]
    x0=min(x for x,y in pts)-35; y0=max(y for x,y in pts)+35
    largura=max(x for x,y in pts)-x0+35;altura=y0-min(y for x,y in pts)+35
    def point(n):return f"{xy[n][0]-x0:.1f},{y0-xy[n][1]:.1f}"
    def linha(path,attrs):
        return '<polyline points="'+' '.join(map(point,path))+'" '+attrs+'/>'
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Mapa de cobertura {area}" viewBox="0 0 {largura:.1f} {altura:.1f}"><rect width="100%" height="100%" fill="#fafaf7"/>']
    for u,v in tracos:
        if any(x0<=xy[n][0]<=x0+largura and y0-altura<=xy[n][1]<=y0 for n in (u,v)):
            svg.append(linha([u,v],'fill="none" stroke="#b7bdbb" stroke-width="2"'))
    for pol in predios: svg.append(linha(pol,'fill="#e1e5de" stroke="#939e91"'))
    for path in rotas:svg.append(linha(path,'fill="none" stroke="#327b99" stroke-width="3"'))
    for j,n in enumerate(candidatos):
        x,y=xy[n][0]-x0,y0-xy[n][1]
        color="#c74622" if j in js else "#68766d"
        svg.append(f'<circle cx="{x}" cy="{y}" r="{6 if j in js else 2.5}" fill="{color}"><title>{cids[j]} {escape(refs[j])}</title></circle>')
    for n in dict.fromkeys(demandas):
        did = "/".join(d[-3:] for d,v in zip(dids,demandas) if v==n)
        x,y=xy[n][0]-x0,y0-xy[n][1]
        svg.append(f'<circle cx="{x}" cy="{y}" r="8" stroke="#1f5267" fill="none"/><text x="{x+8}" y="{y-7}" font-family="sans-serif" font-weight="bold" font-size="12" stroke="white" paint-order="stroke" stroke-width="3">{did}</text>')
    legenda=''.join(f'<li>{d} · {escape(n)}</li>' for d,n in zip(dids,nomes))
    locais=''.join(f'<li>{cids[j]} · {escape(refs[j])}</li>' for j in js)
    (PASTA/f"mapa_{area}.html").write_text(f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Cobertura {area}</title><style>body{{font:16px/1.5 system-ui;max-width:960px;margin:auto;padding:24px;color:#193c42}}svg{{width:100%;border:1px solid #ccd3cd}}li{{break-inside:avoid}}ul{{columns:2}}@media(max-width:620px){{ul{{columns:1}}}}</style><h1>{area} · cobertura a 150 m</h1><p>Anel azul = demanda · Vermelho = estação escolhida · Cinza = outro candidato · Linha azul = percurso atribuído. Norte para cima.</p>'+''.join(svg)+'</svg><p>Cartografia: © <a href="https://www.openstreetmap.org/copyright">colaboradores do OpenStreetMap</a>. Seleção de pontos e estimativas para o estudo acadêmico.</p><h2>Estações escolhidas</h2><ul>'+locais+'</ul><h2>Pontos de demanda</h2><ul>'+legenda+'</ul></html>',encoding="utf-8")

if __name__ == "__main__":
    executar()

