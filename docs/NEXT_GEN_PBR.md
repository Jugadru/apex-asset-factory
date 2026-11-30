# Bake PBR da v0.3.0.3.1

A revisão usa os 12 modelos de origem já fixados em integration-lock.json. Cada LOD recebe seu próprio atlas UV2 de 2048 × 2048 com albedo, normal em espaço tangente, oclusão, roughness, metallic e emissive. O mapa ORM reúne os três canais em R, G e B. Os monopostos produzem emissive preto porque os materiais de origem não emitem luz. O GT contém pixels emissivos nos quatro níveis.

## Baking e revisão

O Blender 5.3.0 RC usa os materiais autorados como fonte de cor e propriedades. Para o normal, cada LOD recebe uma referência tessellada derivada da própria malha, com subdivisão simples, micro-normal autorada, cage de 0,2 mm e distância máxima de raio de 1 mm. A referência do M01 LOD0 tem 67.592 triângulos para um alvo de 15.912. Ela é derivada da geometria autorada. Os texels cuja projeção ficou fora do hemisfério esperado foram substituídos pelo normal de uma segunda passagem feita diretamente sobre a superfície. Depois da correção, o teste do núcleo das ilhas encontrou zero texels com canal azul abaixo de 128. O AO usa os mapas já assados de cada pacote. Os hashes dos canais e as contagens estão em [evidence/next-gen-pbr](../evidence/next-gen-pbr).

Os arquivos originais conservam os manifestos anteriores. As versões Blender de revisão incorporam os novos mapas. A visualização opcional em Godot usa o atlas do M01 LOD0 no carro focal apenas durante a captura e restaura os materiais depois. A grade em movimento continua usando os GLBs originais. O shader de revisão deriva a base do normal a partir de UV2. A inspeção em jogo do atlas cobre o carro focal no LOD0 e a pintura Ion. Os outros níveis e pinturas foram validados no caminho original do jogo.

### Reproduzir uma família

```sh
# Use gt-rc3 / gt, c02 / monoposto-2012 ou m01 / monoposto-moderno.
for lod in 0 1 2 3; do
  blender --factory-startup -b "$source/apex-$source_stem-lod$lod.blend" \
    --python-exit-code 1 --python next_gen/bake_pbr.py -- "$lod" "$bakes" --asset "$asset"
done
python3 next_gen/package_pbr.py "$source" "$bakes" "$asset" "$source_stem"
for lod in 0 1 2 3; do
  blender --factory-startup -b "$source/apex-$source_stem-lod$lod.blend" \
    --python-exit-code 1 --python next_gen/review_pbr.py -- "$bakes" "$review" "$asset" "$lod"
done
```

Passe `--render` na etapa Blender de revisão para exportar as duas vistas de estúdio. O pacote final inclui os hashes das texturas, fontes de revisão e capturas.

## Limites do Apex-Assets

A busca pelo nome exato `Jugadru/Apex-Assets` retornou HTTP 404. A análise cobre o Asset Factory acessível e o armazenamento experimental no Advanced-3D-Modeling.

- O limite interno de 32 MiB está no validador, na leitura do registro e no empacotamento PBR. O perfil atual ainda tem guardas independentes de 4 MiB para JSON, 320.000 linhas de atributos, 360.000 índices por accessor e 820.000 linhas decodificadas no total. Aumentar o limite de bytes não muda essas guardas, a lista de extensões aceitas ou o limite de geração de texturas do pipeline legado.
- Num processo de teste isolado, um GLB sintético de 31 MiB passou no teto de 32 MiB. Os casos de 33 e 63 MiB passaram apenas com teto experimental de 64 MiB. O caso de 65 MiB foi rejeitado. O teste de 63 MiB chegou a 80.448 KiB de RSS; o de 31 MiB, a 47.572 KiB. O padding mede o custo de leitura, sem simular o custo de decodificar mapas densos ou subprocessos concorrentes. [Medição](../evidence/next-gen-pbr/glb-byte-limit.txt)
- Para GLBs acima de 32 MiB, a alteração indicada é um perfil explícito de 64 MiB propagado pelo validador, registro e empacotador. O perfil precisa testar imagens decodificadas, picos de memória no registro e concorrência. A leitura em blocos e o hash incremental reduzem cópias. O padrão atual permanece em 32 MiB. O maior GLB do M01 tem 3.061.212 bytes e está abaixo desse teto.
- Para distribuição, pacotes por veículo e mapas separados evitam concentrar o tamanho em um único GLB. GitHub Releases aceita arquivos abaixo de 2 GiB por asset. Git comum rejeita arquivos acima de 100 MiB. Git LFS é uma opção para fontes grandes que precisam de histórico, com consumo de armazenamento e banda por versão. [GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) · [GitHub e arquivos grandes](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github) · [Git LFS e cobrança](https://docs.github.com/en/billing/concepts/product-billing/git-lfs)

## Pacotes e aprovação

O arquivo APEX-NEXT-GEN-PBR-2048.zip contém os 12 conjuntos de mapas, as fontes Blender de revisão, as capturas de estúdio do M01, os manifestos das três fontes originais e os logs. SHA-256 do ZIP `acd092993fc752e314fa8a06e9ea651d0065edeeda681e45d6b6092ae33f6ab3`. As prévias do M01 são produzidas na branch `qa/monoposto-moderno-m01-in-game` em `c7afe1f8a4b67ec3894b85c742ab0fd8fc14ab7d`. [Pré-release privada](https://github.com/Jugadru/Advanced-3D-Modeling/releases/tag/apex-next-gen-experimental-20261129) · [Branch do jogo](https://github.com/Jugadru/APEX-Simulation/tree/qa/monoposto-moderno-m01-in-game)

A validação local em jogo passou no SHA acima. Silverstone, Monza, Spa e Singapura mantiveram 24 carros, 90 ticks e hashes esportivos e de replay idênticos à grade histórica. Os testes verificaram pivôs, DRS, rodas, pintura alternativa, transições de LOD, serviço nos boxes e os dois casos GdUnit. Silverstone foi capturado em Compatibility e Forward+ na GTX 1650, com vistas frontal e traseira do material original e do bake do carro focal.

Para a revisão humana, o arquivo APEX-M01-ARTISTIC-REVIEW.zip inclui as capturas, logs e relatórios. O manifesto artístico tem SHA-256 `96f96960ea2b1494ce0e00e9df10e2facd8e04fc8c1b23a6fe031f1db5ca6a19` e fixa o manifesto original M01, o pacote do bake, o commit do jogo e os hashes das vistas. O proprietário aprovou este manifesto. O FAST oficial passou no commit candidato e a v0.3.0.3.1 está homologada. [Recibo de aprovação](https://github.com/Jugadru/apex-asset-factory/blob/integration/next-gen-vehicle-replacement/evidence/next-gen-pbr/homologation.json) · [FAST oficial](https://github.com/Jugadru/APEX-Simulation/actions/runs/46509879382). [Manifesto artístico](https://github.com/Jugadru/apex-asset-factory/blob/integration/next-gen-vehicle-replacement/evidence/next-gen-pbr/M01-ARTISTIC-REVIEW.json) · [Pré-release privada](https://github.com/Jugadru/Advanced-3D-Modeling/releases/tag/apex-next-gen-experimental-20261129)
