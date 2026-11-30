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
