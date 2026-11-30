# Monoposto moderno · M01

Candidato de staging criado após a homologação do Monoposto 2012 C02. O desenho original usa nariz baixo, halo, carenagens afuniladas, bordas do assoalho e um flap traseiro separado. O envelope e as interfaces seguem o protótipo 2020 da Asset Factory. A referência foi reproduzida a partir de tools/asset_factory/demo_wheel_2020.json. O contrato identifica esse GLB por SHA‑256.

## Conteúdo

- Chassi em estações longitudinais, cockpit rebaixado e halo modular. O Blender verifica as duas junções traseiras, a junção do arco com o suporte dianteiro e o contato desse suporte com o chassi.
- Asa dianteira com elementos em cascata, suportes separados e flap DRS com pivô próprio. O Godot verifica a continuidade da pose do flap e das rodas nas trocas de LOD.
- Quatro níveis explícitos com malhas próprias. A tesselação do conjunto de roda, os flaps, as carenagens do assoalho e os acessórios de cockpit variam entre níveis. O halo permanece presente nos quatro níveis.
- Dois conjuntos de pintura e patrocínio, UV0 artística e um atlas UV2 independente de 2048 por nível. O bake Cycles é de oclusão ambiente. Micronormais e rugosidade usam mapas procedurais.

## Reprodução

```sh
APEX_VEHICLE=monoposto-moderno ./next_gen/run.sh /tmp/apex-moderno-m01 /path/to/blender /path/to/godot --gpu
python3 next_gen/summarize.py /tmp/apex-moderno-m01
python3 next_gen/textures.py /tmp/apex-moderno-pinturas --asset monoposto-moderno --sponsor "EQUIPE" --tagline "PATROCINADOR"
```

O ensaio de GPU usa grades estáticas de 20, 30 e 40 carros. A movimentação das rodas e do DRS é visual, e as verificações do halo medem o encaixe das malhas. A revisão artística e a validação no jogo são etapas da homologação do M01.
