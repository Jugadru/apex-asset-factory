# Monoposto 2012 · candidato C02

Primeira revisão para staging, iniciada após a homologação do GT RC3. A geometria é original e usa o GLB histórico somente como referência dimensional e de interfaces.

## Construção

- Chassi em estações longitudinais com degrau no nariz e cockpit rebaixado. Banco, encosto, volante, caixa de ar e carenagens laterais são módulos separados.
- Asa dianteira com perfis de altura variável, endplates, difusor e flap traseiro com pivô DRS. O DRS é uma articulação visual independente.
- Pneus de raio 0,3135 m, aros e cubos articulados nos eixos históricos. As camadas de detalhe reduzem tesselação, raios, acessórios de cockpit, freios e braços de suspensão conforme a distância.
- O envelope de referência é 1,80 × 4,80 × 1,10 m. Os quatro GLBs mantêm os 71 nomes e transformações do ativo histórico. Nós vazios preservam as interfaces de módulos simplificados. O pivô DRS é adicional.
- A pintura UV0 usa regiões separadas para chassi e duas carenagens. Cada LOD tem seu próprio UV2 em 2048 e bake de oclusão ambiente. Micronormais e rugosidade usam mapas procedurais em UV0. Propriedades metálicas são definidas por material.

## Reprodução e checagens

Use a versão estável do Blender 5.3, Godot 4.7.2 e um diretório novo. O modo GPU requer uma sessão gráfica.

```sh
APEX_VEHICLE=monoposto-2012 ./next_gen/run.sh /tmp/apex-2012-c02 /path/to/blender /path/to/godot --gpu
python3 next_gen/summarize.py /tmp/apex-2012-c02
python3 next_gen/textures.py /tmp/apex-2012-pinturas --asset monoposto-2012 --sponsor "EQUIPE" --tagline "PATROCINADOR"
```

A auditoria no Blender confere áreas, sobreposições positivas, tangentes, conectividade por módulo, profundidade do cockpit e a interseção amostrada entre pneus e chassi, carenagens, assoalho e asa dianteira. O Godot verifica atributos importados, contrato dos pivôs, limites de distância, roda, DRS e troca das pinturas. A matriz de GPU usa grades estáticas de 20, 30 e 40 carros e compara LOD explícito com LOD0 fixo.

O C02 é um candidato isolado. A homologação exige revisão artística da revisão exata e validação no consumidor APEX.
