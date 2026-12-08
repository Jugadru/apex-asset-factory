# v0.3.0.3B — nova tentativa (draft)

Base: main d130b0c608685f2709eb63313b540abca097a4f4, versão homologada 0.3.0.3.1. PR #22 já integrada (merge dec918307c2eead244a1f0a19ae360f318fde223); PR #24 Endurance E04 já integrada. Não reabrir #17 ou mesclar #18 diretamente. O Git confirma que a revisão antiga #17 002c7900e836b24ad8b1ce3426cdf3871ed567a6 e a revisão #18 d7246e5749ad8604da5547feb535d0bd32d49f29 são ancestrais da main por integrações posteriores. O último commit da #17 be558911972d8aa977c0af31077da208f3413a00 não é ancestral. Não reverter a cadeia homologada.

## Auditoria #18
CI 46295530687: 127 testes PASS; GT parcial 15080/8168/4904 triângulos; zero LOD automático no perfil explícito por design; UV/tangentes, pivôs e interfaces PASS na fixture combinada; LOD3 MISSING; A/B FAIL com 1271/1268/1270 pixels diferentes. PARTIAL_NATIVE_PASS não é homologação. Bake e desempenho NOT_RUN. Preservar a PR como histórico experimental, sem merge adicional.

## Novo escopo
Preservação de regressões dos quatro veículos Next-Gen (16 LODs autorados). A primeira etapa fixa os recibos históricos exatos de #22 e #24, verifica seus campos de geometria e equivalência e mantém separada a evidência nova. Não modificar geradores, assets, perfis de importação, controlador ou contratos compartilhados nesta etapa. Os 520 LODs automáticos históricos são um gate diferente, não certificado pelos 16 explícitos; nenhum critério histórico é relaxado. A v0.3.0.3B é uma designação de candidato solicitada pelo proprietário, não uma versão publicada nem uma substituição retroativa da 0.3.0.3.1.

Antes de promoção: executar novamente os 16 LODs nos motores fixados, verificar UV0/UV2, sobreposição, tangentes, PBR, pivôs, transições, PNG/pixel A/A e A/B e estabilidade com grade de carros. Comparar com hashes de manifesto, preservar veículos históricos e exigir FAST oficial no SHA candidato do jogo caso haja integração. Acesso aos pacotes privados necessário. Nenhuma aprovação nova inferida de recibos antigos. Sem merge automático.

O teste de contratos local/CI apenas valida os recibos congelados; não comprova nova execução Blender/Godot. Status inicial de reprodução e promoção: NOT_RUN/BLOCKED.

## Saneamento arquitetural

[Auditoria de dependências](DEPENDENCY_AUDIT_03B.md): #18 encerrada; extração das funções somente leitura usadas pelo Next-Gen. #19 permanece experimental, sem merge direto. A revalidação de quatro veículos exige ampliar a cobertura do bridge para E04.

## Cobertura E04

O manifesto e os sete arquivos adicionais do E04 foram fixados a partir de `qa/endurance_e04/inputs.sha256` no SHA homologado do jogo `26542ce8a36d0dfccddd70787ff335f0f597b568`. Os cinco runners usam o catálogo comum de quatro veículos. A execução completa usa diretório novo; a matriz parcial não é apresentada como homologação. Os três hashes anteriores permanecem intactos. A cobertura estrutural não substitui reexecução nativa dos pacotes privados.
