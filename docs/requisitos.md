# Requisitos

Histórias de usuário do ordem-tpk-predictor, com critérios de aceite. O usuário é o mestre de
uma mesa de Ordem Paranormal RPG (1ª edição) que quer balancear um encontro antes da sessão.

## RF01 — Probabilidade de TPK de um encontro

**Como** mestre, **quero** informar a party e as criaturas de um encontro e ver a chance de
TPK, **para** balancear o combate antes da sessão.

- Mostra P(TPK) e P(pelo menos uma morte), com P(morte) ≥ P(TPK).
- Mostra a classificação da regra do livro (fácil, equilibrado, difícil; p. 177) ao lado.
- Mostra os fatores que mais pesam no risco daquele encontro.
- Responde na hora pelo modelo e permite confirmar com Monte Carlo (1.000 simulações).

## RF02 — Fichas da minha aventura

**Como** mestre, **quero** colocar as fichas dos agentes da minha aventura, **para** testar o
encontro contra a party real, e não só contra agentes genéricos.

- A ficha aceita classe, NEX, atributos, graus das perícias de combate (Luta, Pontaria,
  Fortitude, Iniciativa), arma e proteção. PV, Defesa e ataque saem das regras do livro.
- Campos de ajuste opcionais (PV máximo, Defesa, bônus de ataque, bônus de dano,
  resistências) fazem a ficha bater com o papel quando poderes, origem ou trilha mudam os
  números, já que o simulador não modela poderes.
- Fichas inválidas pelas regras são recusadas com uma mensagem que diz o que corrigir.
- A party pode ser salva e carregada em arquivo (YAML) para reutilizar entre sessões.
- Quando a party fica fora do que o modelo viu no treino, a ferramenta avisa e usa o Monte
  Carlo como resposta principal.

## RF03 — Fichas e cenários pré-definidos

**Como** mestre, **quero** ter um conjunto de fichas pré-definidas e de cenários de
criaturas, **para** testar encontros contra perfis diferentes de party e de ameaça.

- Parties prontas criadas pelo projeto (não as fichas do site da editora), em vários NEX,
  com composições diferentes (equilibrada, só combatentes, frágil).
- Parties icônicas com agentes das campanhas oficiais e seus retratos da wiki, em fichas montadas
  pelo projeto a partir dos artigos (ADR 0006), listadas antes das genéricas.
- Cenários de criaturas prontos (horda fraca, chefe único, humanos armados, misto), com
  versão em ameaças genéricas (publicável) e em ameaças reais (uso local).
- Uma matriz parties × cenários mostra P(TPK) de cada combinação, com confirmação por Monte
  Carlo da célula escolhida.
- As fichas pré-definidas usam o mesmo formato das fichas do RF02, então o mestre pode
  partir de uma delas e editar.

## RF04 — Demonstração em qualquer computador

**Como** mestre, **quero** rodar a ferramenta em qualquer computador, sem GPU, **para** não
depender de uma máquina específica.

- Roda só com CPU; nada pesado acontece durante a demo (o modelo vem pronto).
- Funciona sem o catálogo real de criaturas (usa as ameaças genéricas, ADR 0001) e sem o
  arquivo do modelo (cai para Monte Carlo, com aviso).
- Há três formas de abrir: app online, Colab e local com uv.


## Painel de personas (29/11/2026)

Histórias levantadas com quatro personas fictícias, cada uma olhando a ferramenta de um ângulo:

| Persona | Perfil |
|---|---|
| Bia | Mestre iniciante, 19 anos, com medo de matar a party sem querer; prepara a sessão pelo celular |
| Marcos | Mestre veterano tático, campanha em NEX 45%+, cria criaturas próprias, desconfia de simplificações |
| Lia | Mestre narrativa que faz stream; quer clímax mortal mas justo e ajuste rápido |
| Duda | Jogadora cujo personagem morreu numa luta que pareceu injusta |

Os itens abaixo refinam os RF01–RF04 e acrescentam requisitos novos.

### Refinamentos de RF01–RF04

Os critérios abaixo se somam aos que já existem em cada RF. Entre parênteses estão as personas que pediram cada critério.

#### RF01: Probabilidade de TPK de um encontro

Critérios novos:

- **RF01.a** Toda P(TPK) e P(morte) também aparece como frequência, arredondada para inteiro: "em 100 combates assim, a party inteira cai em cerca de 12". (Bia, Lia)
- **RF01.b** No topo aparece um veredito com texto e cor, nunca só cor: tranquilo / tenso / perigoso / mortal. As faixas de P(TPK) ficam escritas na tela: <5%, 5–15%, 15–35%, >35%. (Bia)
- **RF01.c** A regra do livro (p. 177) vem com uma frase que explica o que ela compara ("soma do VD das ameaças ÷ soma do NEX dos agentes") e com a conta feita na tela. (Bia, Lia)
- **RF01.d** Quando a classificação do livro e o veredito da simulação discordam (ex.: o livro diz "equilibrado" e P(TPK) > 35%), um aviso de uma frase explica a discordância. (Bia)
- **RF01.e** Todo resultado traz, sem precisar clicar, um aviso fixo e curto: "Estimativa do simulador de combate. Não considera rituais, Sanidade/enlouquecer, poderes de classe e trilha, posicionamento/cobertura/fuga, reações defensivas (esquiva, bloqueio) nem habilidades especiais das criaturas." Cada item tem uma frase sobre o efeito típico. Exemplo: "criaturas que conjuram rituais ou atacam a Sanidade tendem a ser mais perigosas do que o número mostra"; "agentes com cura ou reações defensivas tendem a sobreviver mais". (Bia, Marcos, Lia, Duda)
- **RF01.f** O aviso do RF01.e ganha destaque visual em três casos: a party tem ocultista, algum agente tem NEX ≥ 40%, ou o mestre marcou uma caixa como "as ameaças usam rituais/efeitos de Sanidade", "a party tem cura" ou "a party tem ritual de dano em área". As caixas só mudam o texto qualitativo, que diz em que direção o risco real tende a ir. O número calculado não muda. O aviso aponta para os campos de ajuste manual do RF02. (Bia, Marcos, Lia)
- **RF01.g** O resultado do Monte Carlo traz intervalo de confiança de 95% e o número de simulações, ex.: "12% (10–14%), 1.000 simulações". (Marcos, Lia, Duda)
- **RF01.h** Quando o modelo e o Monte Carlo diferem mais que um limiar documentado (padrão: 10 p.p.), um aviso explícito de discordância aparece, e o Monte Carlo passa a ser a resposta principal. (Lia, Marcos, Duda)
- **RF01.i** Os fatores que mais pesam vêm de um método nomeado (SHAP ou importância por permutação) e aparecem em linguagem de mesa, com o sentido e o tamanho do efeito. Exemplo: "Defesa média da party 18 contra ataque +15: as ameaças acertam ~80% dos ataques". Nomes de feature como `soma_vd_norm` não aparecem. (Marcos)
- **RF01.j** O texto usa linguagem de estimativa ("estimado", "nas condições simuladas") e nunca afirma "o encontro é seguro" ou "ninguém vai morrer". (Duda)
- **RF01.k** A mesma entrada sempre dá o mesmo resultado. O modelo é determinístico e o Monte Carlo usa semente fixa por padrão (ver RNF03). (Bia)

#### RF02: Fichas da minha aventura

Critérios novos:

- **RF02.a** Para cada agente, PV, Defesa, bônus de ataque e dano aparecem em duas colunas: "calculado pelas regras" e "usado na simulação". Os valores alterados por ajuste manual ficam destacados, com a origem do ajuste (ex.: "ajuste: PV máximo"). (Duda)
- **RF02.b** Rituais, poderes e reações declarados na ficha que o simulador não modela entram numa lista "Não considerado na simulação", com o nome de cada item. Nada é descartado em silêncio. (Duda)
- **RF02.c** Cada ajuste manual aceita uma observação (ex.: "Trilha Tropa de Choque: +PV"). A observação é salva no YAML da party e aparece quando a party é carregada. (Duda)
- **RF02.d** Se a ficha declara poderes e não tem nenhum ajuste, aparece o aviso: "Esta ficha tem poderes que podem mudar PV/Defesa; confira os ajustes." (Duda)
- **RF02.e** As mensagens de ficha inválida são em português simples e dizem o campo e o valor esperado. Ex.: "Grau de Luta 'veterano' exige NEX ≥ 35%". (Bia)
- **RF02.f** O aviso de fora da distribuição usa o termo "fora do que o modelo viu no treino", explicado em uma frase, e nunca "OOD" ou "out-of-distribution". A região de treino usada pelo aviso é a mesma documentada no data card (RF16). O aviso tem teste automatizado, além de existir na tela. (Bia, Lia)

#### RF03: Fichas e cenários pré-definidos

Critérios novos:

- **RF03.a** Entre os cenários prontos há pelo menos 3 encontros de demonstração que contam uma história: um "equilibrado pelo livro" que a simulação marca como perigoso, um fácil e um TPK quase certo.
- **RF03.b** Pelo menos um encontro em que o modelo e a regra do livro discordam fica documentado, com a explicação do porquê. Ex.: mesma soma de VD, mas um único chefe com crítico alto contra muitos ataques fracos. (Marcos)

#### RF04: Demonstração em qualquer computador

Critérios novos:

- **RF04.a** `make demo-check` confere em menos de 60 s as dependências, o carregamento do modelo, uma predição e um Monte Carlo pequeno, e imprime OK/FALHA por item.
- **RF04.b** A demo abre com os encontros do RF03.a já carregados.
- **RF04.c** Sem internet, a versão local abre com as ameaças genéricas e o modelo empacotado. Sem o arquivo do modelo, cai para o Monte Carlo com um aviso visível na tela.
- **RF04.d** Os tempos de predição e de Monte Carlo são medidos numa CPU comum e escritos no README (metas no RNF01). (Lia)
- **RF04.e** Um plano B gravado (vídeo curto ou capturas de tela) segue o mesmo roteiro e está linkado no README.
- **RF04.f** A demo mostra a tabela de métricas contra os baselines (RF14), para quem usa ver a evidência sem sair da ferramenta.

### Novos requisitos funcionais

#### RF05: Anatomia do combate

**Como** mestre (ou jogadora), **quero** ver como o combate costuma se desenrolar, e não só P(TPK), **para** saber se o encontro tem tensão, se vira massacre ou passeio, e quem é o elo fraco.

Pediram: Bia, Marcos, Lia, Duda.

- Todos os números saem das mesmas 1.000 simulações da confirmação do RF01, sem rodar simulação extra.
- Duração do combate: mediana e faixa dos percentis 10–90, em rodadas. Também a rodada mediana do primeiro agente caído, a rodada mediana do TPK (quando houve) e P(party vence).
- Histograma de "agentes caídos/morrendo no fim do combate" (0, 1, 2, … todos), em "X em 100".
- P(nenhum agente perde metade dos PV), como indicador de "combate fácil demais".
- Tabela por agente, com o nome da ficha: P(ficar morrendo), P(morrer) e rodada mediana em que caiu. O agente com maior P(morte) fica destacado, junto com o principal fator associado (ex.: "dano massivo em 40% das mortes"). Os valores são coerentes com P(pelo menos uma morte).
- Fração das mortes por dano massivo e fração das quedas em que o golpe decisivo foi crítico.
- Abrir o log rodada a rodada de uma simulação que terminou em TPK e de uma que terminou em vitória (ataque, rolagem, acerto/erro, dano, PV restante, estado morrendo).

#### RF06: Sugestões de ajuste das ameaças

**Como** mestre, **quero** sugestões concretas de ajuste quando o encontro está perigoso (ou fácil demais), cada uma com o risco resultante, **para** consertar o encontro sem tentativa e erro.

Pediram: Bia, Lia, Duda.

- Quando P(TPK) passa de um limite configurável (padrão 15%), P(morte) passa de 30% ou o livro diz "difícil" (razão ≥ 1,5), a ferramenta lista de 2 a 4 ajustes que reduzem o risco: remover uma ameaça ou trocá-la por uma de VD menor. Cada ajuste vem com P(TPK), P(morte) e a classificação da p. 177 resultantes. Exemplo: "sem a ameaça VD 80: P(TPK) cai de 22% para 6%".
- Quando P(morte) < 2% e o livro diz "fácil", a ferramenta pode sugerir **um** ajuste que aumenta a dificuldade.
- O mestre pode definir uma faixa-alvo: P(TPK) máximo e intervalo de P(morte). As sugestões levam a essa faixa em até 2 passos. Se nenhuma chega lá, a ferramenta avisa em vez de sugerir algo fora da faixa.
- Cada sugestão se aplica com um clique e a tela recalcula pelo modelo. A sugestão diz que pode ser confirmada pelo Monte Carlo.
- As sugestões só mexem nas ameaças (quantidade e VD), nunca nas fichas dos agentes.
- **Restrição ética (Duda):** não existe modo "buscar encontro com P(TPK) = X%" nem botão que adiciona ameaças até uma meta de mortes. O P(TPK) da faixa-alvo é sempre um teto, nunca um alvo.

#### RF07: Ajuste rápido e comparação A/B

**Como** mestra que ajusta encontros entre outras tarefas, **quero** mudar a quantidade e o VD das ameaças com botões +/- e ver o resultado atualizar sozinho, **para** sentir o efeito de cada mudança sem preencher o formulário de novo.

Pediu: Lia.

- Cada grupo de ameaças tem botões +/- de quantidade e um seletor de VD. Qualquer mudança recalcula pelo modelo em < 1 s numa CPU comum, sem botão "calcular".
- O valor anterior e a variação ficam visíveis: "TPK 4% → 11% (+7 p.p.)".
- Um encontro pode ser fixado como "versão A" e comparado lado a lado com a versão atual (B).
- A confirmação por Monte Carlo continua sendo uma ação separada.

#### RF08: Modo apresentação

**Como** mestra que faz live, **quero** um painel limpo em português para mostrar no stream, **para** mostrar o perigo do encontro ou explicar depois por que ele foi justo.

Pediu: Lia.

- O botão "Modo apresentação" esconde os formulários, os nomes de modelo, SHAP e qualquer termo em inglês.
- O painel mostra a classificação do livro com a razão VD/NEX, um medidor de perigo com cores e texto, e P(TPK) e P(morte) como frequência ("42 em 1.000").
- A opção "esconder ameaças" troca nomes e fichas por "???".
- O texto principal tem ≥ 24 px, fica legível em 720p e funciona no modo escuro. Todo o texto usa os termos do sistema: agentes, ameaças, NEX, VD, PV, morrendo.
- O aviso de limitações do RF01.e aparece em letra menor.

#### RF09: Resumo copiável e encontros salvos

**Como** mestre (ou jogadora depois da sessão), **quero** salvar um encontro e exportar um resumo curto, **para** pedir ajuda, lembrar o que testei ou conversar sem acusação sobre um combate que já aconteceu.

Pediram: Bia, Duda.

- Um encontro (party + ameaças) pode ser salvo com nome e data e reaberto sem refazer a entrada.
- O botão "copiar resumo" gera no máximo 10 linhas em markdown compatível com Discord: NEX e classe de cada agente, VD e quantidade de cada ameaça, P(TPK), P(morte), classificação do livro e se o resultado foi confirmado por Monte Carlo.
- Exportação em uma página (Markdown ou HTML) com: soma de VD, soma de NEX, razão e classificação, P(TPK), P(morte) total e por agente, a lista de mecânicas não modeladas e a versão do modelo.
- A opção "versão sem spoiler" esconde nomes e VD das ameaças e mostra só o veredito.
- Nunca inclui stat blocks de criaturas reais, só nome e VD (ADR 0001).

#### RF10: Criaturas próprias (homebrew)

**Como** mestre que cria as próprias criaturas, **quero** cadastrar uma criatura com os números que vou usar na mesa, **para** testar o chefe da minha campanha, e não uma ameaça genérica parecida.

Pediu: Marcos.

- A criatura (formulário ou YAML) tem: nome, VD, PV, Defesa, Iniciativa, ataques (bônus, dados e tipo de dano, margem de ameaça, multiplicador de crítico), ataques por turno, resistências e imunidades.
- Um campo obrigatório faltando ou um valor impossível é recusado com uma mensagem que diz qual campo corrigir. Valores impossíveis: PV ≤ 0, margem de ameaça fora de 2–20, multiplicador < 2.
- O cenário salvo e recarregado dá a mesma P(TPK) no Monte Carlo com a mesma semente.
- Uma criatura fora da faixa de treino (ex.: dano por turno acima do máximo visto para aquele VD) dispara o aviso e o Monte Carlo vira a resposta principal.
- Criaturas homebrew ficam só na máquina local (mesma regra do ADR 0001).

#### RF11: Varredura de um parâmetro

**Como** mestre ajustando um chefe, **quero** variar um parâmetro numa faixa e ver a curva de risco, **para** achar o ponto em que a luta fica tensa sem virar TPK.

Pediu: Marcos.

- O mestre escolhe o parâmetro (PV, Defesa, bônus de ataque, dano, número de ataques, número de capangas), o intervalo e o passo. O gráfico mostra P(TPK) e P(morte) por valor, com o valor atual destacado.
- A curva sai do modelo. O mestre pode confirmar até 5 pontos por Monte Carlo, que aparecem com IC.
- Uma faixa-alvo destaca os valores que caem nela, ou a ferramenta diz que nenhum cai (mesma restrição ética do RF06).
- A classificação do livro aparece ao longo do eixo, e os pontos fora da faixa de treino ficam marcados de forma diferente.

#### RF12: Ondas, fases e PV inicial

**Como** mestre que conduz o combate em fases, **quero** simular a luta do jeito que vou rodá-la na mesa, **para** não supor que todo mundo entra na rodada 1 com PV cheio.

Pediu: Marcos.

- Cada criatura tem um campo opcional "entra na rodada N" (padrão 1).
- Uma criatura pode ter uma segunda fase ativada por limiar de PV, com outros ataques e outra Defesa. A troca aparece no log.
- A party pode começar com uma porcentagem do PV (ex.: 70%).
- Encontros com fases ou ondas usam o Monte Carlo como resposta principal e avisam que o modelo não foi treinado nesse formato.

#### RF13: Ajustes de combate para aproximar poderes

**Como** mestre de mesa de NEX alto, **quero** aproximar rituais e poderes com ajustes simples, **para** ver quanto eles mudam o risco.

Pediu: Marcos.

- A ficha e a criatura aceitam ajustes opcionais: cura de PV por rodada, dano extra médio por rodada, chance por rodada de um alvo perder o turno e bônus de Defesa por N rodadas. O Monte Carlo usa esses ajustes.
- O resultado "só regras básicas" e o resultado "com ajustes" aparecem lado a lado.

#### RF14: Relatório de avaliação com baselines

**Como** mantenedor do projeto, **quero** comparar o modelo com baselines simples, **para** julgar se o aprendizado de máquina agrega algo além da regra do livro.


- `reports/` (ou um notebook executado e versionado) traz uma tabela com Brier, log loss e AUC para P(TPK) e para P(morte), com pelo menos 3 linhas: prevalência constante, regressão logística só com a razão VD/NEX do livro, e o modelo final.
- As métricas têm intervalo de confiança (bootstrap ou desvio entre seeds).
- Uma curva de calibração do modelo contra o Monte Carlo nos encontros de referência fica em `reports/figures/`.
- Os encontros de referência usam N ≥ 5.000 simulações cada, com o erro-padrão binomial informado.
- Uma frase diz se o modelo vence a regra do livro e por quanto. Se não vencer, isso fica escrito.
- O split treino/teste é feito por encontro, e o relatório diz isso.

#### RF15: Reprodução com um comando

**Como** mantenedor do projeto, **quero** regenerar o dataset, o modelo e as métricas numa máquina limpa, **para** confirmar que os números publicados saem do código.


- O README tem a seção "Como reproduzir", com os comandos exatos e o tempo esperado em CPU.
- `make reproduce-small` gera um dataset reduzido, treina e grava as métricas em < 10 min numa CPU comum.
- Rodar duas vezes com a mesma semente dá o mesmo hash do dataset processado e as mesmas métricas até a 3ª casa decimal.
- Cada modelo salvo em `models/` leva um JSON de metadados com semente, commit e hiperparâmetros.
- O CI no GitHub roda `make verify`, com badge no README.
- O `uv.lock` está versionado, e nenhum passo depende de `livro/` nem do catálogo real.

#### RF16: Data card do dataset simulado

**Como** mantenedor do projeto, **quero** um data card do dataset sintético, **para** avaliar a qualidade e a preparação dos dados.


- Tamanho do dataset, regras de sorteio dos encontros, faixas de cada variável e histogramas de NEX, razão VD/NEX e P(TPK).
- Quantas simulações geram cada rótulo e qual o erro-padrão resultante. Também se o alvo é a frequência simulada ou um evento 0/1.
- Como o desbalanceamento foi tratado: a fração de encontros com P(TPK) ≈ 0 ou ≈ 1 e o que foi feito a respeito (estratificação por razão, pesos).
- Cada número de regra em `configs/` tem a página do livro. Testes unitários do simulador conferem PV por NEX, Defesa, crítico, morrendo e dano massivo.
- A região de treino documentada é a mesma usada pelo aviso do RF02.f.

#### RF17: Registro de experimentos

**Como** mantenedor do projeto, **quero** ver os modelos e as features testados, **para** avaliar se a escolha do modelo final foi justificada por experimento.


- Uma tabela compara ≥ 3 famílias de modelo (ex.: regressão logística, gradient boosting, rede pequena) com as mesmas métricas e o mesmo split do RF14.
- Uma curva de aprendizado mostra a métrica em função do número de encontros de treino.
- Uma ablação compara grupos de features: só a razão VD/NEX; + PV e Defesa; + dano esperado por rodada; todas.
- A estabilidade dos fatores do RF01.i entre seeds é mostrada.
- A escolha final é justificada num ADR em `docs/adr/` ou num parágrafo do relatório.

### Requisitos não funcionais

- **RNF01: Tempo de resposta.** A predição do modelo responde em < 1 s e o Monte Carlo de 1.000 simulações em < 10 s numa CPU comum. Os dois tempos são medidos e publicados no README. (Lia, Bia)
- **RNF02: Offline e só CPU.** A versão local funciona sem internet, sem GPU, sem o livro e sem o catálogo real. Isso refina o RF04.
- **RNF03: Estabilidade.** A mesma entrada dá a mesma saída. O Monte Carlo usa semente fixa por padrão, e a semente aparece no resultado. (Bia, Marcos)
- **RNF04: Reprodutibilidade.** Pipeline com semente fixa, hash do dataset, metadados por modelo e CI verde (detalhes no RF15).
- **RNF05: Direitos autorais e privacidade.** Nenhuma ficha real de criatura, nenhum trecho do livro e nenhuma criatura homebrew vai para o repositório público (estado atual **e** histórico do git), para o app online ou para qualquer serviço externo. Resumos e exportações levam só nome e VD (ADR 0001). (Marcos, Bia, Duda)
- **RNF06: Linguagem.** A interface é em português. Termos de ML (surrogate, OOD, SHAP) não aparecem ou vêm explicados em linguagem de mesa ("fora do que o modelo viu no treino"). Os termos do sistema são agentes, ameaças, NEX, VD, PV, morrendo. (Bia, Lia)
- **RNF07: Honestidade estatística.** Todo número do Monte Carlo tem IC 95% e N. A discordância entre modelo e Monte Carlo acima do limiar é sinalizada. Não aparece precisão falsa, como "12,4%" sem intervalo. (Marcos, Lia, Duda)
- **RNF08: Transparência da simulação.** A documentação e a tela (num "saiba mais") dizem qual política de alvo as criaturas e os agentes usam: quem ataca quem, se a criatura continua atacando o agente caído, se a party foca o chefe. (Marcos)
- **RNF09: Validade da avaliação.** O split é por encontro, para não vazar dados entre treino e teste. O aviso de fora da distribuição tem teste automatizado. O ruído do rótulo é documentado.
- **RNF10: Acessibilidade e celular.** O veredito nunca depende só da cor. A tela de resultado cabe em 360 px de largura sem rolagem horizontal. (Bia)

### Ética e limitações

1. **Circularidade.** O modelo é validado contra o mesmo simulador que gerou os dados. As métricas mostram que ele imita o simulador, não que ele prevê mortes numa mesa real. Não houve validação com mesas reais. Isso aparece como limitação, não como resultado.
2. **Mecânicas não modeladas, em duas direções.** O simulador não modela rituais, Sanidade/enlouquecer, poderes de classe e trilha, posicionamento, cobertura, fuga, reações defensivas nem habilidades especiais das criaturas. Sem reações e cura, o risco para a party tende a sair **superestimado**. Contra criaturas cuja ameaça principal é ritual ou dano mental, tende a sair **subestimado**. Em NEX ≥ 40% essas mecânicas pesam mais. (todas as personas)
3. **Ameaças genéricas.** As ameaças por VD são a média do catálogo (ADR 0004), sem imunidades, habilidades nem o perfil "muitos ataques fracos × um golpe enorme". Dois cenários com a mesma soma de VD podem ter riscos bem diferentes. O relatório compara as ameaças reais com as genéricas. (Bia, Marcos, Lia, Duda)
4. **Argumento de autoridade.** O número não deve encerrar a conversa da mesa ("a IA disse que estava equilibrado"). A ferramenta apoia a decisão do mestre e o combinado da sessão zero sobre letalidade, mas não os substitui, nem substitui o improviso (fuga, negociação, criatura recuar). (Bia, Lia, Duda)
5. **Uso para garantir mortes.** A mesma informação serve para proteger ou para caçar a party. A ferramenta escolhe proteger: as sugestões reduzem o risco, o P(TPK) é sempre um teto, e não existe busca por P(TPK) alvo (RF06). O README traz uma seção "Uso responsável". (Duda, Lia, Marcos)
6. **O agregado esconde o agente mais frágil.** Um P(TPK) baixo pode esconder um encontro feito contra um único jogador. Por isso o risco por agente aparece no RF05. (Duda)
7. **Fichas customizadas.** Ajustes manuais esquecidos ou invisíveis simulam o agente mais fraco ou mais forte do que ele é. Por isso a comparação regras × simulação e a lista do que não foi considerado (RF02.a–d). (Duda)
8. **Precisão aparente e ruído do rótulo.** Com 1.000 simulações, 3% e 6% podem estar dentro do ruído. Parte do "erro" do modelo é ruído do próprio gabarito. (Marcos)
9. **Explicações enganosas.** Fatores de risco instáveis ou calculados com um método mal escolhido explicam errado por que o encontro é letal. A estabilidade é verificada no RF17. (Marcos)
10. **Política de alvo.** A IA das criaturas na simulação é uma escolha fixa e pode ser menos tática que a de um mestre real (RNF08). (Marcos)
11. **Propriedade intelectual.** A licença MIT cobre só o código. Ordem Paranormal é propriedade intelectual da Jambô/Cellbit. As fichas reais ficam só na máquina local (ADR 0001), e a versão pública usa ameaças genéricas.
