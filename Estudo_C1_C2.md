# Localização de estações de coleta seletiva na USP São Carlos

Resumo dos arquivos do estudo com dados reais. O texto completo está em `Relatorio_Final.pdf`.

## Resultado

Com até 150 m de caminhada, 7 estações bastam para os 15 prédios escolhidos no C1 e 5 estações para os 8 do C2. A maior caminhada até a estação mais próxima ficou em 147,2 m no C1 e 107,6 m no C2. Os mapas [C1](mapa_C1.html) e [C2](mapa_C2.html) mostram uma solução ótima e os trajetos. Pode haver outras escolhas de locais com o mesmo número de estações.

| Caminhada admitida | C1 | C2 | Total de estações |
|---:|---:|---:|---:|
| 50 m | 12 | 8 | 20 |
| 100 m | 7 | 6 | 13 |
| 150 m | 7 | 5 | 12 |
| 200 m | 5 | 5 | 10 |
| 250 m | 4 | 5 | 9 |

De 100 para 150 m, só o C2 economizou uma estação. Entre 150 e 250 m, a redução foi toda no C1. As duas áreas são resolvidas separadamente porque nenhuma estação atende a outra área.

## Como montamos a instância

Demandas: 23 prédios escolhidos pelo nome no OpenStreetMap (prédios de aula, bibliotecas, os dois restaurantes universitários, ginásio e espaços de convivência). Cada prédio é representado pelo nó da rede de caminhos mais próximo do seu contorno; o afastamento fica registrado em `pontos.csv` (o maior é 34,4 m, no Auditório Sérgio Mascarenhas). O bandejão da Área 1 entrou como D15, por último, para não mudar a numeração dos outros prédios.

Candidatos: todo nó de demanda é candidato. Para cada par de demandas a 60–300 m uma da outra, acrescentamos o nó mais próximo do meio do caminho, se ele estiver a pelo menos 25 m dos candidatos já existentes. Isso deu 27 candidatos no C1 e 9 no C2.

Percursos: caminhos, ruas de pedestres, escadas, vias de serviço e algumas ruas do OpenStreetMap, sem trechos privados, proibidos a pedestres ou internos. Menores caminhos calculados com Dijkstra.

Otimização: o HiGHS (via `scipy.optimize.milp`) resolve o modelo de cobertura; a heurística gulosa com fase de melhoria serve de comparação. Nos dez cenários, a relaxação linear deu o mesmo valor do ótimo inteiro e o guloso também chegou a esse valor, então a otimalidade está garantida pelos limitantes primal e dual.

## Reprodução

Execute `python estudo_campus.py` (Python, NumPy e SciPy 1.9 ou mais recente) para regenerar tudo a partir de `C1.osm` e `C2.osm`, e depois `python Figuras/gerar_mapas.py` (usa ReportLab) para os mapas em PDF do relatório. Os testes com malhas sintéticas estão em `Cobertura_USP_simulado.ipynb`. Recortes originais: [consulta C1](https://api.openstreetmap.org/api/0.6/map?bbox=-47.904,-22.010,-47.892,-21.998) e [consulta C2](https://api.openstreetmap.org/api/0.6/map?bbox=-47.943,-22.013,-47.922,-21.989). Cartografia © [colaboradores do OpenStreetMap, ODbL](https://www.openstreetmap.org/copyright).

| Arquivo | Conteúdo |
|---|---|
| pontos.csv | IDs das demandas e candidatos, nomes, coordenadas, referências OSM e afastamentos |
| distancias_C1.csv e distancias_C2.csv | Distâncias a pé, em metros, de cada demanda a cada candidato |
| cenarios.csv | Por área e raio: estações do ótimo e do guloso, relaxação linear, nós de branch-and-bound, tempo, caminhada máxima e média |
| percursos.csv | Estação atribuída a cada demanda, distância e sequência de nós do caminho |
| mapa_C1.html e mapa_C2.html | Mapas da solução para 150 m |
