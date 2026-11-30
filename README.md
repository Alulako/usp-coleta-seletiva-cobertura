# Localização de lixeiras de coleta seletiva na USP São Carlos

Trabalho final de SME0510 – Introdução à Pesquisa Operacional (2026), ministrada pela professora Maristela Oliveira dos Santos.

O modelo de cobertura de conjuntos minimiza o número de estações de coleta que atendem a pontos selecionados nas Áreas 1 e 2 do campus dentro de um limite de caminhada. O estudo usa 23 pontos de demanda e 36 candidatos. Com limite de 150 m, o mínimo é de sete estações na Área 1 e cinco na Área 2.

- [Relatório final em PDF](Relatorio_Final.pdf) e [fonte LaTeX](Relatorio_Final.tex)
- [Mapa da Área 1](Figuras/mapa_C1_impressao.pdf) e [mapa da Área 2](Figuras/mapa_C2_impressao.pdf)
- [Resumo dos dados e dos resultados](Estudo_C1_C2.md)

## Reproduzir o estudo

Use Python 3.12. Na raiz do repositório, crie um ambiente virtual.

```sh
python -m venv .venv
```

Ative com `.\.venv\Scripts\Activate.ps1` no PowerShell ou `source .venv/bin/activate` no macOS/Linux. Depois execute:

```sh
python -m pip install -r requirements.txt
python estudo_campus.py
python Figuras/gerar_mapas.py
```

O primeiro script usa os recortes locais `C1.osm` e `C2.osm` para calcular as distâncias a pé, resolver os cenários com HiGHS e comparar os resultados com a heurística gulosa e a relaxação linear. Ele regrava os CSVs e os mapas HTML. O segundo script gera os mapas em PDF em `Figuras/`. As contagens de estações são comparáveis às do relatório. Os tempos de execução variam com a máquina e a carga de trabalho.

Para rodar os experimentos sintéticos, instale o JupyterLab e abra o notebook. Execute todas as células na ordem em que aparecem.

```sh
python -m pip install jupyterlab
jupyter lab Cobertura_USP_simulado.ipynb
```

Para recompilar o relatório, use pdfLaTeX com os pacotes do preâmbulo, incluindo `abntex2`, `newtx` e `pgfplots`. Execute duas vezes para atualizar o sumário e as referências internas.

```sh
pdflatex -halt-on-error Relatorio_Final.tex
pdflatex -halt-on-error Relatorio_Final.tex
```

## Dados e resultados

| Arquivo | Conteúdo |
|---|---|
| `C1.osm`, `C2.osm` | Recortes originais da cartografia utilizada |
| `pontos.csv` | Demandas e candidatos, com nomes, coordenadas e identificadores |
| `distancias_C1.csv`, `distancias_C2.csv` | Menores distâncias estimadas pela rede de caminhos, em metros |
| `cenarios.csv` | Estações escolhidas, valores da relaxação linear, tempos e distâncias |
| `percursos.csv` | Estação atribuída a cada demanda e sequência de nós do trajeto |
| `mapa_C1.html`, `mapa_C2.html` | Mapas da solução para 150 m, para abrir no navegador |

Dados cartográficos © [colaboradores do OpenStreetMap](https://www.openstreetmap.org/copyright), sob [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Os recortes foram obtidos em 29 de novembro de 2026. As distâncias são estimativas baseadas na rede mapeada. A posição da entrada dos edifícios e a viabilidade física dos pontos de instalação precisam de confirmação em campo.
