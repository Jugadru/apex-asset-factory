# Integração experimental de veículos Next-Gen

## Fontes

GT RC3, Monoposto 2012 C02 e Monoposto moderno M01. Cada pacote reúne 4 fontes Blender, 4 GLBs com PBR e LOD próprio, pinturas, mapas AO, captura e manifesto por artefato. Os pacotes ficam na [pré-release privada do Advanced-3D-Modeling](https://github.com/Jugadru/Advanced-3D-Modeling/releases/tag/apex-next-gen-experimental-20261129). O arquivo integration-lock.json fixa o SHA-256 dos manifestos. GT e C02 têm recibos de homologação local em evidence/. A aprovação artística e a integração no jogo do M01 continuam pendentes.

## Arquitetura e histórico

- A [PR #17](https://github.com/Jugadru/apex-asset-factory/pull/17) preserva o gate histórico de LOD automático e mede UV, área mínima e distorção. Os novos veículos mantêm o UV2 autorado por nível. O bridge confere o pacote antes de copiá-lo, preservando índices, tangentes e atlas por identidade de bytes.
- O controlador nativo da [PR #18](https://github.com/Jugadru/apex-asset-factory/pull/18) seleciona quatro cenas por distância com histerese. O caminho de importação experimental desativa a geração automática.
- A [PR #19](https://github.com/Jugadru/apex-asset-factory/pull/19) separa persistência das tangentes no GLB e restauração da ordem no formato nativo. O bridge reutiliza os leitores de atributos e índices. A reescrita de tangentes foi reservada a modelos que exigem recuperação. Os GLBs destes três pacotes já incluem tangentes válidas. A cópia mantém também a ordem original do GLB. A igualdade visual após a importação continua sendo um gate separado.
- A integração parte da main bfb8f28. O validador preserva a opção UV2 do trabalho experimental e o perfil standalone de rodas já integrado à main.

## Execução

```sh
./next_gen/integration_native.sh /diretorio/dos/pacotes-extraidos /novo/diretorio/de-evidencias /caminho/blender /caminho/godot
PYTHONPATH=tools python3 next_gen/equivalence.py /diretorio/de-evidencias
```

O runner usa Blender 5.3 e Godot 4.7.2. A comparação captura A/A, GLB de origem e GLB staged pelo GLTFDocument, cena importada pelo editor e .scn empacotado em diretório sem GLB. O comparador exige igualdade de pixels e de SHA do PNG. O benchmark usa três repetições por condição nas grades de 1, 10, 20, 30 e 40 carros. Use os relatórios de cada arquivo para a decisão de promoção. Os assets históricos e a Foundation ficam fora da etapa de escrita.

## Resultados nativos

| Veículo | LOD0 | LOD1 | LOD2 | LOD3 |
|---|---:|---:|---:|---:|
| GT RC3 | 14.496 | 10.088 | 5.936 | 3.320 |
| Monoposto 2012 C02 | 15.724 | 11.812 | 7.320 | 4.340 |
| Monoposto moderno M01 | 15.912 | 12.112 | 8.364 | 5.320 |

Os 12 GLBs passaram na validação nativa do Blender e do Godot, com zero triângulos subpixel no UV2 em 2048, zero sobreposições indevidas no atlas e zero tangentes inválidas. O Godot confirmou os pivôs e a ausência de LODs automáticos no caminho experimental. O Blender verificou 192 poses da mecânica por veículo. As duas reexportações independentes de cada fonte Blender coincidiram em SHA-256 entre si e com os GLBs do manifesto. Os relatórios incluem análise de cobertura e distorção do atlas. O pacote inclui AO assado, normal de microdetalhe e roughness procedurais. O bake PBR completo a partir de alta resolução segue pendente.

| Caminho no Godot 4.7.2 | Igualdade PNG e de pixels |
|---|---:|
| GLB original em processos independentes, A/A | 12/12 |
| GLB preparado pelo bridge e carregado pelo GLTFDocument, A/B | 12/12 |
| Cena .scn criada pelo GLTFDocument e carregada sem GLB, A/B | 12/12 |
| Importação padrão do editor em relação ao GLB direto | 0/12 |
| Cena .scn salva após a importação do editor em relação ao GLB direto | 0/12 |
| Cena .scn salva após a importação do editor em relação ao próprio editor | 12/12 |

O diagnóstico de recuperação de ordem da PR #19 encontrou reordenação dos índices. A recuperação conservadora foi interrompida nos 12 casos porque o pareamento de faces orientadas falhou em superfícies como discos de freio e dutos. A escrita de índices no modo headless também falhou na releitura. Desligar a geração de malhas de sombra no GT LOD0 preservou a divergência. O exportador experimental gera a cena nativa pelo GLTFDocument antes da importação do editor e mantém as imagens incorporadas. O gate estrito continua reprovado devido ao caminho do editor.

## Desempenho medido

NVIDIA GTX 1650 com driver 595.99.02, Godot Compatibility, 1280×720. Foram 90 ensaios em cena de laboratório, três repetições por condição e com 1, 10, 20, 30 e 40 veículos. Parte da rodada do GT coincidiu com a execução dos testes locais de contrato. As métricas de quadro e os contadores do renderer estão nos CSVs e JSONs. Os dados por quadro estão no pacote de evidências.

| Veículo, 40 carros | Primitivas, LOD0 fixo → LOD explícito | Quadro p50, ms | Quadro p95, ms | FPS equivalentes ao p50 | Troca LOD, CPU p95 |
|---|---:|---:|---:|---:|---:|
| GT RC3 | 1.159.684 → 704.724 | 4,525 → 4,491 | 6,118 → 5,397 | 221,0 → 222,7 | 9 µs |
| Monoposto 2012 C02 | 1.257.924 → 825.396 | 5,784 → 6,203 | 6,510 → 6,953 | 172,9 → 161,2 | 11 µs |
| Monoposto moderno M01 | 1.272.964 → 873.444 | 6,131 → 6,532 | 8,205 → 8,456 | 163,1 → 153,1 | 12 µs |

Os FPS equivalentes são calculados por 1000 dividido pelo tempo p50 em milissegundos. A troca mede 4000 transições por conjunto e encerra na submissão pela CPU. A redução de primitivas não trouxe ganho consistente no tempo de quadro.

## Entrega e promoção

Os caminhos dos GLBs e seus SHA-256 por LOD estão nos três relatórios bridge.json em [evidence/next-gen-integration](https://github.com/Jugadru/apex-asset-factory/tree/integration/next-gen-vehicle-replacement/evidence/next-gen-integration). As fontes .blend ficam na raiz de cada pacote, de lod0 a lod3, e seus hashes constam nos manifestos incluídos. O ZIP de evidências inclui capturas A/A e A/B, métricas brutas e as 12 cenas .scn geradas pelo GLTFDocument. Seu SHA-256 é `dda8e5c84a56f3c8746201186470420d3394c7af77a9f7184e62949759f339b3`. [Pacotes privados e evidências](https://github.com/Jugadru/Advanced-3D-Modeling/releases/tag/apex-next-gen-experimental-20261129).

A PR #22 permanece em rascunho. A v0.3.0.3.1 segue sem homologação. A divergência do importador, o bake PBR completo e a homologação artística e em jogo do M01 continuam pendentes. A Foundation e os veículos históricos foram preservados. [PR #22](https://github.com/Jugadru/apex-asset-factory/pull/22) · [CI de contratos](https://github.com/Jugadru/apex-asset-factory/actions/runs/46395381483/job/141767955749).
