| **UNIVERSIDADE FEDERAL DO SUL E SUDESTE DO PARÁ FACULDADE DE SISTEMAS DE INFORMAÇÃO – FACSI CURSO: SISTEMAS DE INFORMAÇÃO DISCIPLINA: SISTEMAS DISTRIBUÍDOS PROFESSOR: GLEISON DE OLIVEIRA MEDEIROS**  | **NOTA \_\_\_\_\_\_\_\_**  |
| --- | --- |
| GRUPO: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_  | DATA: \_\_\_/\_\_\_/2026  |

## TRABALHO 2 – SISTEMAS DISTRIBUÍDOS 

### Desenvolvimento de uma Aplicação Web Distribuída com Integração de Serviços e 

### Tolerância a Falhas 

| **Modalidade**  | Trabalho em grupo  |
| --- | --- |
| **Tecnologias**  | Frontend Web, Backend, APIs REST/JSON ou SOAP/XML  |
| **Arquitetura**  | Frontend + Backend + pelo menos quatro serviços independentes  |
| **Avaliação**  | 10,0 pontos  |

# 1. CONTEXTUALIZAÇÃO 

No primeiro trabalho, os grupos desenvolveram aplicações cliente-servidor capazes de consultar diferentes serviços independentes, utilizando sockets TCP, multithreading e processamento concorrente. Nesta segunda etapa, cada grupo deverá evoluir a solução desenvolvida, transformando-a em uma aplicação Web funcional, com interface gráfica, backend e integração entre serviços distribuídos. 

Aplicações reais não dependem necessariamente de um único servidor. Plataformas de comércio eletrônico, sistemas bancários, aplicações de transporte e serviços de informação utilizam diferentes componentes distribuídos para atender às solicitações dos usuários. 

Entretanto, essa distribuição também introduz desafios importantes: serviços podem ficar indisponíveis, respostas podem demorar, conexões podem ser interrompidas e diferentes componentes podem apresentar comportamentos inesperados. 

Dessa forma, não basta implementar a comunicação entre os sistemas. A aplicação deverá possuir mecanismos para identificar, tratar e contornar situações de falha, procurando manter seu funcionamento mesmo quando parte da infraestrutura estiver indisponível. 

Cada grupo deverá implementar uma solução funcional baseada no tema desenvolvido no Trabalho 1. 

# 2. OBJETIVOS 

## 2.1 Objetivo geral Desenvolver uma aplicação Web distribuída, integrando frontend, backend e serviços independentes por meio de protocolos de comunicação utilizados em aplicações modernas, implementando mecanismos de tratamento de falhas, gerenciamento de latência e disponibilidade dos serviços. 

## 2.2 Objetivos específicos 

- evoluir a aplicação desenvolvida no Trabalho 1; 
- construir uma interface Web funcional para interação com o usuário; 
- desenvolver um backend responsável pelo processamento das solicitações; 
- implementar comunicação entre serviços utilizando APIs REST/JSON ou SOAP/XML; 
- integrar diferentes serviços independentes; 
- implementar mecanismos de timeout e tratamento de erros; 
- desenvolver estratégias de recuperação diante da indisponibilidade de serviços; 
- investigar os impactos da latência na comunicação distribuída; 
- implementar mecanismos para evitar que a falha de um serviço comprometa toda a aplicação; 

<div></div>

- realizar experimentos envolvendo disponibilidade, desempenho e tolerância a falhas. 

3. **PROPOSTA DO SISTEMA** 

Cada grupo deverá manter o tema escolhido no Trabalho 1. A aplicação deverá possuir uma interface Web que permita ao usuário realizar as operações principais do sistema. 

Por exemplo, o grupo que desenvolveu um comparador de preços deverá disponibilizar uma interface para pesquisa de produtos e comparação de preços; o grupo de passagens deverá permitir pesquisas de viagens; o grupo de combustíveis deverá permitir consultar preços e comparar postos. Os demais grupos deverão seguir a mesma lógica, respeitando o domínio da aplicação original. 

Os serviços independentes deverão continuar existindo, porém agora serão acessados por meio de interfaces Web e APIs. 

4. **ARQUITETURA DA APLICAÇÃO** 

A aplicação deverá possuir, no mínimo, três camadas ou componentes principais: 

## 4.1 Frontend – Interface Web Responsável pela interação com o usuário. Deverá permitir: 

- realizar consultas; 
- apresentar os resultados recebidos do backend; 
- exibir mensagens de erro e indisponibilidade; 
- informar quando determinado serviço não respondeu; 
- apresentar resultados parciais quando algum fornecedor estiver indisponível. Tecnologias sugeridas: HTML, CSS, JavaScript ou React. 

## 4.2 Backend – Servidor da aplicação Responsável pelo processamento das solicitações recebidas do frontend. Deverá: 

- receber as requisições dos usuários; 
- consultar os serviços independentes; 
- gerenciar a comunicação entre os componentes; 
- consolidar os resultados; 
- tratar erros e timeouts; 
- implementar estratégias de recuperação; 
- retornar os resultados ao frontend. Tecnologias sugeridas: Python com Flask ou FastAPI. 

## 4.3 Serviços distribuídos – Servidores independentes Cada grupo deverá implementar ou adaptar pelo menos quatro serviços independentes, correspondentes às fontes de informação do Trabalho 1. Cada serviço deverá: 

- executar independentemente dos demais; 
- disponibilizar uma interface de comunicação; 
- receber requisições do backend; 
- retornar respostas estruturadas; 
- permitir a configuração de atrasos artificiais; 
- permitir simular situações de indisponibilidade. Os serviços poderão executar na mesma máquina, utilizando portas diferentes, ou em máquinas distintas. 

5. **PROTOCOLOS DE COMUNICAÇÃO** 

Cada grupo deverá escolher uma das alternativas abaixo para implementar a comunicação entre o backend e os serviços independentes. 

## Alternativa A – API REST com JSON 

Implementar serviços Web utilizando HTTP e mensagens no formato JSON. Exemplo de requisição: GET /api/produtos?nome=arroz 

Exemplo de resposta: { 

```
  "servico": "Fornecedor A",   "produto": "Arroz", 
  "preco": 29.90, 
  "status": "sucesso" 
} 
```

Poderão ser utilizados métodos HTTP como GET, POST, PUT e DELETE, conforme as necessidades da aplicação. 

## Alternativa B – Web Services SOAP com XML 

Implementar a comunicação utilizando o protocolo SOAP, com mensagens estruturadas em XML. 

Exemplo simplificado de mensagem: ` <soap:Envelope>  `

```
  <soap:Body> 
    <ConsultarProduto> 
      <nome>Arroz</nome>     </ConsultarProduto> 
  </soap:Body> </soap:Envelope> 
```

Os grupos que escolherem SOAP deverão apresentar o formato das mensagens, as operações disponibilizadas e o contrato de comunicação dos serviços. Recomenda-se a utilização de WSDL. 

Observação: a escolha do protocolo deverá ser documentada. Não será suficiente apenas converter objetos em JSON ou XML: deverá existir efetivamente comunicação entre componentes independentes por meio do protocolo escolhido. 

6. **TOLERÂNCIA A FALHAS E DISPONIBILIDADE** 

Esta é uma das partes mais importantes do trabalho. Uma aplicação distribuída precisa continuar oferecendo funcionalidades mesmo quando algum dos seus componentes apresenta problemas. 

## 6.1 Timeout 

O backend deverá estabelecer um tempo máximo de espera para cada serviço. Caso determinado serviço não responda dentro do limite estabelecido, a solicitação deverá ser encerrada ou considerada expirada. 

Exemplo: Serviço A responde em 200 ms; Serviço B responde em 500 ms; Serviço C demora 8 segundos; Serviço D não responde. O backend não deverá ficar aguardando indefinidamente os serviços C e D. O grupo deverá definir e justificar o tempo máximo de espera utilizado. 

## 6.2 Indisponibilidade de serviços 

O sistema deverá identificar quando um serviço estiver fora do ar. Se o sistema consulta quatro fornecedores e um deles está indisponível, os outros três deverão continuar sendo consultados. 

O frontend deverá apresentar os resultados disponíveis e informar que houve falha na comunicação com determinado fornecedor. A aplicação não deverá simplesmente encerrar toda a operação por causa da falha de um único serviço. 

## 6.3 Retry – Nova tentativa de comunicação Implementar uma estratégia de repetição automática de requisições quando ocorrer uma falha temporária. O grupo deverá definir em quais situações uma nova tentativa será realizada, quantas tentativas serão permitidas e qual intervalo será utilizado entre elas. Não deverão ocorrer tentativas infinitas. 

## 6.4 Circuit Breaker – Disjuntor de serviços Implementar um mecanismo que identifique serviços que estejam apresentando falhas recorrentes. Quando determinado serviço ultrapassar um limite de falhas, o backend deverá interromper temporariamente as chamadas para ele, evitando novas solicitações desnecessárias. 

Após determinado intervalo, o sistema deverá permitir uma nova tentativa para verificar se o serviço voltou a funcionar. O grupo deverá demonstrar o funcionamento desse mecanismo durante a apresentação. 

## 6.5 Resultados parciais e degradação controlada O sistema deverá conseguir apresentar resultados mesmo quando parte dos serviços estiver indisponível. Uma consulta a quatro fornecedores poderá retornar informações de apenas três deles. O usuário deverá receber os dados disponíveis, acompanhado da indicação de que um dos serviços não respondeu. 

## 6.6 Registro de falhas O backend deverá registrar informações sobre: 

- serviço consultado; 
- data e horário da solicitação; 
- tempo de resposta; 
- ocorrência de timeout; 
- erros de comunicação; 
- tentativas de recuperação; 
- situação de disponibilidade. Os registros deverão permitir analisar o comportamento da aplicação durante os experimentos. 

7. **SIMULAÇÃO DE FALHAS** 

Os grupos deverão desenvolver recursos para provocar falhas controladas nos serviços. A simulação deverá ser realizada de maneira intencional, permitindo testar a capacidade de recuperação da aplicação. Cada serviço deverá permitir, no mínimo: 

1. funcionamento normal; 
2. atraso artificial na resposta; 
3. indisponibilidade temporária; 
4. recuperação após a indisponibilidade. Exemplo ilustrativo de atraso artificial: 

```
import time  
def consultar_produto():     time.sleep(5) 
```

`     return {"produto": "Arroz", "preco": 29.90} ` O grupo deverá desenvolver uma forma de ativar e desativar essas condições durante os testes. 

# 8. REQUISITOS FUNCIONAIS E NÃO FUNCIONAIS 

## 8.1 Requisitos funcionais Cada grupo deverá especificar pelo menos dez requisitos funcionais, adaptados ao tema. 

- RF01 – O sistema deverá disponibilizar uma interface Web para o usuário. 

<div></div>

- RF02 – O sistema deverá receber solicitações por meio do frontend. 
- RF03 – O backend deverá consultar pelo menos quatro serviços independentes. 
- RF04 – O sistema deverá utilizar REST/JSON ou SOAP/XML. 
- RF05 – O backend deverá consolidar as respostas recebidas. 
- RF06 – O sistema deverá identificar serviços indisponíveis. 
- RF07 – O sistema deverá apresentar resultados parciais. 
- RF08 – O sistema deverá permitir simular atrasos artificiais. 
- RF09 – O sistema deverá implementar novas tentativas de comunicação. 
- RF10 – O sistema deverá registrar os tempos de resposta e as falhas. 

## 8.2 Requisitos não funcionais Cada grupo deverá especificar pelo menos seis requisitos não funcionais. 

- RNF01 – A aplicação deverá possuir frontend e backend independentes. 
- RNF02 – Os serviços deverão executar independentemente. 
- RNF03 – A comunicação deverá utilizar o protocolo escolhido. 
- RNF04 – O sistema deverá possuir mecanismos de timeout. 
- RNF05 – A indisponibilidade de um serviço não deverá interromper completamente a aplicação. 
- RNF06 – O sistema deverá permitir a realização de experimentos de desempenho e tolerância a falhas. 

9. **EXPERIMENTOS OBRIGATÓRIOS** 

## Os grupos deverão realizar experimentos para avaliar o comportamento da aplicação em diferentes condições. Experimento 1 – Funcionamento normal 

Executar consultas com todos os serviços disponíveis. Registrar o tempo total de resposta, o tempo individual de resposta dos serviços e a quantidade de resultados recebidos. 

## Experimento 2 – Latência da rede Configurar atrasos artificiais em um ou mais serviços. Realizar consultas utilizando diferentes valores de atraso e analisar os impactos no tempo de resposta da aplicação. 

## Experimento 3 – Serviço indisponível Desativar um dos serviços durante uma consulta. Verificar se a aplicação continua funcionando, se os demais serviços respondem normalmente, se o usuário recebe resultados parciais e se a falha é registrada. Experimento 4 – Falhas recorrentes e Circuit Breaker 

Provocar falhas sucessivas em determinado serviço. Demonstrar a identificação das falhas, a abertura do circuito, o bloqueio temporário das chamadas, a tentativa de recuperação e o retorno ao funcionamento normal. 

## Experimento 5 – Múltiplas requisições simultâneas Realizar várias consultas simultaneamente, utilizando diferentes clientes ou sessões. Avaliar o comportamento do backend, os tempos de resposta e a capacidade de atendimento. 

## Experimento 6 – Recuperação do serviço Interromper um serviço e, posteriormente, restabelecer seu funcionamento. Verificar se a aplicação consegue voltar a consultá-lo sem precisar ser reiniciada. 

## 9.1 Resultados esperados Os grupos deverão apresentar: 

- tabelas com os resultados dos experimentos; 
- pelo menos três gráficos; 

<div></div>

- comparação dos tempos de resposta; 
- análise das situações de falha; 
- discussão dos mecanismos de recuperação; 
- conclusões sobre tolerância a falhas em sistemas distribuídos. 

10. **MODELAGEM E DOCUMENTAÇÃO** 

O grupo deverá atualizar a documentação do Trabalho 1, incluindo: 

- diagrama de casos de uso atualizado; 
- diagrama de arquitetura distribuída; 
- diagrama de sequência de uma operação principal; 
- descrição dos endpoints REST ou das operações SOAP; 
- documentação dos formatos de mensagens; 
- descrição dos mecanismos de tolerância a falhas; 
- diagrama ou representação do funcionamento do Circuit Breaker. 

11. **ENTREGÁVEIS** 

<div></div>

1. **Aplicação Web funcional –** Frontend e backend implementados e integrados aos serviços independentes. 
2. **Código-fonte completo –** Organizado em diretórios, acompanhado das instruções necessárias para instalação e execução. 
3. **Documentação técnica –** Contendo arquitetura, requisitos, protocolos de comunicação, mecanismos de recuperação e modelagem. 
4. **Relatório experimental –** Com descrição dos experimentos, tabelas, gráficos e análise dos resultados. 
5. **Apresentação e demonstração prática –** O grupo deverá demonstrar a aplicação funcionando normalmente e também em situações de falha. 

<div></div>

12. **APRESENTAÇÃO** 

Durante a apresentação, todos os integrantes deverão participar. O grupo deverá demonstrar obrigatoriamente: 

5. a interface Web em funcionamento; 
6. a comunicação entre frontend e backend; 
7. a comunicação entre backend e os serviços independentes; 
8. uma consulta com todos os serviços disponíveis; 
9. uma situação de latência artificial; 
10. a interrupção de um serviço; 
11. a apresentação de resultados parciais; 
12. o funcionamento do Circuit Breaker; 
13. a recuperação de um serviço após uma falha. **A demonstração prática dos mecanismos de tolerância a falhas será indispensável para a avaliação.** 

# 13. CRITÉRIOS DE AVALIAÇÃO 

| **Critério**  | **Pontuação**  |
| --- | ---: |
| Frontend funcional e usabilidade  | 1,0  |
| Backend e arquitetura distribuída  | 2,0  |
| Comunicação REST/JSON ou SOAP/XML  | 1,5  |
| Tratamento de falhas e Circuit Breaker  | 2,0  |
| Experimentos e análise dos resultados  | 1,5  |
| Documentação e apresentação  | 1,0  |
| Demonstração prática  | 1,0  |
| **TOTAL**  | **10,0**  |

# 14. CONSIDERAÇÕES FINAIS 

O Trabalho 2 representa a evolução da aplicação desenvolvida anteriormente, aproximando os alunos de situações encontradas no desenvolvimento de sistemas distribuídos reais. 

O objetivo não é apenas construir uma aplicação com uma interface agradável, mas compreender como diferentes componentes de software se comunicam, como dependem uns dos outros e como devem se comportar diante de falhas. 

Ao final, cada grupo deverá possuir uma aplicação Web funcional, com frontend, backend e serviços independentes, demonstrando integração, comunicação distribuída, gerenciamento de latência e mecanismos de tolerância a falhas. 
