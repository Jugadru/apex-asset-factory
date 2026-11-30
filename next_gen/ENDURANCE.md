# APEX Endurance Next-Gen

O protótipo tem cabine fechada, para-lamas elevados, aleta dorsal, asa traseira e duas pinturas originais. A carroceria parte de novos perfis longitudinais. A referência histórica fornece o envelope de 2,00 × 5,00 × 1,08 m e os nomes, pivôs e eixos dos módulos. Seu GLB está identificado pelo SHA-256 em `godot/legacy-endurance-contract.json`.

Cada nível gera malhas próprias. LOD0 e LOD1 preservam espelhos, aletas do difusor e venezianas com contagens distintas. LOD2 simplifica o perfil dos pneus e remove venezianas e aletas. LOD3 mantém a silhueta, a assinatura luminosa, a cabine e a aleta dorsal, com menos segmentos e âncoras para os módulos retirados.

O fixture usa o seletor explícito da v0.3.0.3.1, com limites de 18, 30 e 45 m e histerese de 2 m. O perfil de importação mantém os LODs automáticos desligados. O pós-importador recoloca as malhas autoradas na hierarquia do editor. Cada GLB contém UV0, UV2 independente e AO assado em 2048.

```sh
APEX_VEHICLE=endurance next_gen/run.sh /novo/diretorio /caminho/blender /caminho/godot
godot --path /novo/diretorio/godot --resolution 1280x720 --script fixture.gd -- /novo/diretorio review
```

A aprovação artística se aplica ao manifesto da revisão. A validação no jogo completo e a promoção são etapas posteriores.

## E04

| LOD | Triângulos |
| --- | ---: |
| 0 | 13.160 |
| 1 | 9.440 |
| 2 | 5.900 |
| 3 | 3.448 |

Blender e Godot passaram na verificação técnica dos quatro níveis. O Godot confirmou 47 pivôs por LOD e o envelope histórico. A auditoria de movimento no Blender encontrou zero interseções em 192 poses amostradas. A menor altitude UV2 importada foi 1,813 px em 2048. As versões anteriores foram descartadas após a inspeção revelar cruzamentos nos arcos e falhas de UV nas tampas. A revisão E04 preserva o topo dos arcos e usa seções terminais convexas.

As duas reexportações de cada fonte reproduziram os bytes do GLB. O GLB direto, a importação pelo editor e as cenas .scn renderizaram com zero pixels diferentes nos quatro LODs. O bake PBR a 2048 inclui albedo, normal, AO, roughness, metallic, emissive e ORM. Os mapas PBR adicionais acompanham o pacote e o GLB de staging carrega AO e os materiais autorados.

Na GTX 1650, 30 ensaios cobriram 1, 10, 20, 30 e 40 carros. Com 40 carros, os LODs explícitos reduziram as primitivas de 1.052.804 para 667.140, com p50 de 4,672 ms frente a 4,555 ms em LOD0 fixo. [Relatórios](../evidence/next-gen-endurance-e04)

O pacote APEX-ENDURANCE-E04.zip inclui os quatro GLBs, fontes Blender, texturas, capturas dianteira e traseira, comparações por LOD e evidência do benchmark. O manifesto para aprovação artística tem SHA-256 `78c316197f110a14511175502c7195d88fd2dc8a702b42e4b3ce2b9716fd4350`. [Pacote e capturas](https://github.com/Jugadru/Advanced-3D-Modeling/releases/tag/apex-next-gen-experimental-20261129)

## Homologação do E04

A aprovação artística foi registrada para o manifesto do E04. A validação no jogo ocorreu em `qa/endurance-e04-in-game` no SHA `26542ce8a36d0dfccddd70787ff335f0f597b568`. Silverstone, Monza, Spa e Singapura preservaram 24 carros, 90 ticks e os hashes esportivos e de replay da grade padrão. A prévia opt-in passou em Compatibility e Forward+ na GTX 1650. Os testes incluíram 47 pivôs por LOD, transições, esterço, giro, serviço de rodas e GdUnit. O FAST oficial passou no mesmo commit. A homologação cobre o asset e a prévia visual na simulação existente. [Recibo](../evidence/next-gen-endurance-e04/homologation.json) · [FAST oficial](https://github.com/Jugadru/APEX-Simulation/actions/runs/46531895797) · [Evidências privadas](https://github.com/Jugadru/Advanced-3D-Modeling/releases/tag/apex-next-gen-experimental-20261129)
