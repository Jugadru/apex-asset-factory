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
