# APEX NEXT-GEN VEHICLES — LOD Architecture

GT de referência para staging. O gerador parte de novos perfis longitudinais e constrói os quatro LODs com estações e módulos próprios. O contrato histórico contém apenas nomes e transformações do GT anterior. A troca de LOD usa quatro cenas GLB, com margem de histerese de 2 m em cada limite.

## Reprodução

Dependências locais · Blender 5.3, Godot 4.7.2, Python 3 com Pillow, DejaVu Sans Bold e Bash. O benchmark precisa de uma sessão gráfica. Execute a partir do checkout da Asset Factory. Use um diretório de saída novo.

```sh
./next_gen/run.sh /tmp/apex-gt-new /path/to/blender /path/to/godot --gpu
python3 next_gen/summarize.py /tmp/apex-gt-new
```

Sem `--gpu`, a geração ainda exporta os quatro GLBs, quatro fontes Blender, quatro bakes e as duas vistas de estúdio do LOD0. O teste headless importa todos os GLBs e verifica a geometria e as transições. O benchmark pode ser repetido depois com `next_gen/benchmark.sh OUT /path/to/godot`.

## Modelagem e dados

- **LOD0** · casco densamente interpolado, defletores e aletas do difusor, lentes e DRL separados, dez raios curvos por roda, disco e pinça, dois braços visuais por canto.
- **LOD1** · perfil do casco e cabine com menos estações, oito raios por roda, aletas e retrovisores simplificados, freios e suspensão visíveis.
- **LOD2** · carroceria e cabine com menos seções, seis raios, freios visíveis, difusor simplificado e suspensão representada pelo adaptador de pose das rodas.
- **LOD3** · silhueta com estações fundamentais, cinco raios, pneus com 12 segmentos e volumes externos principais. Os componentes retirados de cena mantêm seus nomes e pivôs por meio de nós vazios.

A carroceria, a cabine e os módulos são malhas fechadas com bordas manifold. A banda do pneu tem perfil fechado e o eixo local Y em Godot. O teste mede quatro pivôs de roda e o conjunto de 46 nomes e transformações do GLB de referência. O ensaio Blender de folga varre 192 poses discretas entre os quatro LODs, com esterço dianteiro de até ±0,27 rad e curso visual de ±20 mm. Para uso do adaptador em uma cena isolada, instancie `gt_vehicle.gd`, chame `configure` com os quatro `PackedScene` em ordem e passe ao adaptador distância, ângulo de giro, direção e curso visual. O adaptador trabalha em metros e radianos. Materiais de pintura recebem um override por instância.

## UV e PBR

O UV0 do casco preserva a posição da arte entre LODs, com as laterais em orientações opostas. Os demais módulos ocupam uma faixa reservada. O UV2 usa um atlas global por LOD, com alocação por dimensões e um ajuste parcial por comprimento de arco. Os limites são área mínima de 1 px² e menor altura de 1 px por triângulo em 2048, com teste de interseção positiva entre triângulos. A auditoria registra densidade e anisotropia local. Cada atlas reserva 6 px em torno de cada ilha. Cycles usa margem de 4 px no bake AO. A imagem AO do LOD usa UV2, cor base, micro-normal e rugosidade de superfície usam UV0, e valores metálicos são definidos por classe de material. A base neutra dos materiais de cor uniforme explicita UV0 para o importador glTF do Godot.

Para personalizar, altere os parâmetros cromáticos no gerador ou use outra textura no mesmo mapa. `python3 next_gen/textures.py OUT --sponsor "NOME" --tagline "LINHA SECUNDÁRIA"` recria as duas pinturas com o texto informado. Em Godot, `apply_livery(texture, roof_color)` aplica cor de teto e pintura nas quatro distâncias. Grafismos, carenagem e geometrias são autorais para staging. A tipografia DejaVu Sans Bold é rasterizada nas pinturas.

## Critérios de homologação

O fixture técnico valida malhas, contrato geométrico, atlas, AO, tangentes e comportamento visual do seletor. A aprovação artística deve referenciar a identidade exata dos quatro GLBs. A validação no consumidor APEX e a revisão artística são gates de homologação. A bancada isolada não cobre a dinâmica da suspensão, colisões, integração esportiva, revisão artística nem o custo total de uma corrida APEX. Monoposto 2012, monoposto moderno e Endurance aguardam a homologação do GT.

## Monoposto 2012

O [candidato C02](MONOPOSTO_2012.md) usa o mesmo fluxo de exportação e auditoria por meio de APEX_VEHICLE=monoposto-2012.

## Monoposto moderno

O [candidato M01](MONOPOSTO_MODERNO.md) acrescenta halo e carenagens próprias ao fluxo de LODs explícitos. Use APEX_VEHICLE=monoposto-moderno para gerar o conjunto.
