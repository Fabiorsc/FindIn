# FindIn — Contexto para o próximo ciclo de desenvolvimento

> Documento de transição do ciclo atual para o próximo ciclo de atualização do FindIn.

## 1. Situação do projeto

O ciclo atual de desenvolvimento do FindIn foi encerrado. O aplicativo está funcional e sua versão executável foi disponibilizada por meio das Releases do GitHub e apresentada no portfólio da DevBrax.

O próximo ciclo deverá ser tratado como um ciclo de **atualização e evolução**, não como continuação automática das tarefas já concluídas. Nenhuma alteração deve ser iniciada sem antes identificar o objetivo específico da atualização e avaliar o estado atual do repositório.

Este documento registra decisões, arquitetura e ocorrências relevantes para evitar que o próximo ciclo precise reconstruir todo o histórico.

## 2. Objetivo do FindIn

FindIn é uma aplicação desktop desenvolvida em Python com Tkinter para localizar termos e trechos de texto em arquivos e diretórios.

A busca em diretórios é recursiva e considera:
- Conteúdo dos arquivos suportados.
- Nome dos arquivos.
- Caminho completo dos arquivos nos resultados.

Os filtros de arquivos definidos para a interface incluem:
- *.txt
- *.docx
- *.xlsx
- *.pdf
- *.log
- *.py
- *.json
- *.csv

Também existem agrupamentos de filtros por tipo (PDF, Word, Excel e texto) e a opção para todos os arquivos. Arquivos temporários do Office iniciados por ~$ são excluídos.

Não reintroduzir .doc e .xls como formatos oficialmente suportados sem uma decisão explícita.

## 3. Arquitetura atual

A responsabilidade do código está distribuída principalmente entre os seguintes módulos:

| Arquivo | Responsabilidade |
|---|---|
| main.py | Inicialização da aplicação Tkinter e configuração da janela principal. |
| search_form.py | Comportamento da tela, eventos, execução da busca e atualização da interface. |
| search_form_ui.py | Construção da interface gráfica, concentrada na função build_ui(self). |
| search_management.py | Coordenação da busca em arquivos e diretórios, enumeração e gerenciamento das tarefas concorrentes. |
| search_file.py | Leitura dos formatos suportados e procura do termo no conteúdo de um arquivo. |
| FindIn.spec | Configuração de empacotamento com PyInstaller. |

O módulo antigo search_engine.py foi considerado obsoleto na arquitetura atual. Não reintroduzi-lo como intermediário sem uma necessidade técnica demonstrada.

### 3.1. Fluxo de busca

Em linhas gerais:
1. A interface solicita a busca ao módulo de gerenciamento.
2. Uma thread dedicada enumera os arquivos do diretório.
3. Os arquivos encontrados são transformados em tarefas.
4. O gerenciador decide se cada tarefa será executada em thread ou processo.
5. O módulo search_file.py realiza a leitura e a busca do conteúdo.
6. Os resultados retornam ao gerenciador, que os encaminha à interface por meio do mecanismo de atualização já existente.

### 3.2. Concorrência

A arquitetura utiliza threads e processos:
- Arquivos .xlsx e .pdf são direcionados a processos.
- Os demais formatos são direcionados a threads.
- O contexto de multiprocessing utilizado no Windows é spawn.
- A fila de retorno dos processos é criada por meio de multiprocessing.Manager().Queue().

Os limites registrados na implementação são:
- NUM_MAX_TAREFAS = (os.cpu_count() or 1) * 2
- NUM_VAGAS_RESERVADAS_THREADS = max(1, math.ceil(NUM_MAX_TAREFAS * 0.15))
- NUM_MAX_PROCESSOS = NUM_MAX_TAREFAS - NUM_VAGAS_RESERVADAS_THREADS

Esses valores representam as decisões adotadas no ciclo anterior. Não os alterar sem discutir a necessidade, os impactos e os resultados esperados.

O ponto de atenção que motivou parte importante do trabalho anterior foi garantir que cada tarefa concluída produza um retorno identificável, inclusive em situações de erro ou exception. Não reintroduzir mecanismos de timeout que liberem uma tarefa ativa simplesmente porque seu retorno demorou a chegar. Qualquer mudança nesse fluxo deve preservar a rastreabilidade entre tarefa iniciada e retorno recebido.

## 4. Interface e acompanhamento da busca

A interface utiliza Tkinter. A atualização de progresso é coordenada por search_form.py, sem atualizar diretamente os componentes da interface a partir das threads ou processos de trabalho.

O mecanismo de monitoramento utiliza chamadas periódicas de after e controle de atualizações pendentes protegido por lock.

O rodapé de progresso foi organizado para apresentar informações como:
- Quantidade de arquivos processados.
- Tempo decorrido.
- Quantidade de núcleos de processamento utilizada como referência de capacidade.

Os conceitos de arquivos lidos e arquivos processados devem continuar distintos quando forem apresentados. Não presumir que os contadores sejam equivalentes.

Uma melhoria identificada, mas não implementada como parte do encerramento deste ciclo, é permitir identificar visualmente qual arquivo está sendo processado. Isso também ajudaria a diagnosticar falhas em buscas longas.

## 5. Tratamento de erros e cancelamento

O tratamento de erros e o retorno das tarefas foram temas centrais do ciclo anterior.

Diretrizes:
- Não descartar silenciosamente resultados concluídos.
- Não considerar que uma tarefa retornou apenas porque seu executor terminou.
- Manter a identificação da tarefa associada ao retorno.
- Erros de leitura e de execução devem permanecer distinguíveis.
- O cancelamento deve respeitar o mecanismo de sinalização já implementado.

Existe uma necessidade futura registrada de consolidar os erros em uma estrutura que permita apresentá-los ao usuário. Essa melhoria deve ser avaliada no próximo ciclo, sem presumir que já esteja implementada.

## 6. Empacotamento e distribuição

O projeto utiliza PyInstaller.

Foram geradas duas modalidades de distribuição:
- **Onefile:** executável único.
- **Onedir:** conjunto de arquivos distribuído em ZIP.

O arquivo main.py já contém a proteção de inicialização para multiprocessing:

~~~python
if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
~~~

Não adicionar essa chamada novamente sem antes verificar o código atual.

### 6.1. Ocorrência observada na versão onedir

Foi relatado um erro semelhante a:

~~~text
PermissionError: [WinError 5] Acesso negado
  File "pyi_rth_multiprocessing.py", line 81, in _freeze_support
  File "multiprocessing\spawn.py", line 113, in spawn_main
  File "multiprocessing\reduction.py", line 79, in duplicate
~~~

O erro ocorreu durante a execução de uma busca, não na abertura inicial do aplicativo.

Em testes posteriores, foram executadas buscas:
- Em uma pasta com poucos documentos e sem PDF ou XLSX.
- Em uma pasta com poucos documentos e um PDF.
- Em uma pasta que continha vários XLSX.

O erro não foi reproduzido nesses testes. Portanto, sua causa permanece indeterminada. Não há evidência suficiente para atribuí-lo exclusivamente ao FindIn, ao PyInstaller, aos PDFs ou aos XLSX.

**Decisão ao encerrar o ciclo:** não alterar o código por causa dessa ocorrência enquanto ela não voltar a acontecer. Se for reproduzida, registrar as circunstâncias, mensagens completas e momento da ocorrência antes de propor mudanças.

## 7. Distribuição e identidade DevBrax

O FindIn é apresentado como produto da DevBrax. O repositório do projeto é:

https://github.com/Fabiorsc/FindIn

A página do projeto no portfólio central da DevBrax está em:

https://devbrax-software.github.io/projetos/findin.html

A página de portfólio oferece os downloads das versões onefile e onedir por meio dos assets da Release mais recente.

A discussão sobre assinatura digital concluiu que:
- A assinatura digital pode ajudar a identificar o publicador e a construir reputação.
- A assinatura não garante ausência de alertas do SmartScreen ou de antivírus.
- A assinatura aplicada pela Microsoft Store a um pacote distribuído pela Store não é transferida automaticamente para um arquivo disponibilizado diretamente no site.
- Programas gratuitos de assinatura para projetos Open Source podem existir, mas dependem de elegibilidade e aprovação.
- Não foi tomada decisão de contratar certificado pago neste ciclo.

Não alterar os canais de distribuição ou a estratégia de assinatura sem uma decisão específica.

## 8. Pendências e pontos para avaliação futura

Os itens abaixo são registros para avaliação, não autorização automática para implementação:

1. **Identificação do arquivo em processamento:** avaliar como exibir na interface o arquivo que está sendo executado.
2. **Consolidação e apresentação de erros:** reunir erros em estrutura adequada e definir como apresentá-los ao usuário.
3. **Busca por nome de arquivo:** confirmar e validar o comportamento da busca pelo termo no nome do arquivo, além da busca no conteúdo.
4. **Diagnóstico do erro onedir:** somente retomar se o PermissionError: [WinError 5] voltar a ocorrer.
5. **Assinatura digital e distribuição:** reavaliar quando houver mais projetos publicados pela DevBrax e fizer sentido investir em identidade de publicador.

A ordem e o escopo desses itens deverão ser decididos no próximo ciclo.

## 9. Regras de trabalho para o próximo ciclo

Ao retomar o projeto:

1. Consultar o estado atual do Git e confirmar branch, commits e arquivos modificados.
2. Ler os arquivos atuais do repositório antes de propor alterações. Este documento é contexto, não substitui o código atual.
3. Definir claramente o problema ou melhoria que será tratada.
4. Discutir alternativas, vantagens, desvantagens e impactos antes de escolher uma solução.
5. Implementar somente o escopo aprovado.
6. Não alterar trechos não solicitados nem aproveitar a tarefa para refatorações paralelas.
7. Ao orientar alterações manuais, indicar **LOCA / ANTES / DEPOIS** e fornecer funções completas quando a alteração envolver uma função.
8. Validar o comportamento após cada alteração e registrar decisões relevantes.

## 10. Encerramento

O ciclo atual do FindIn está encerrado. O aplicativo permanece como versão funcional publicada. O próximo trabalho será iniciado como um novo ciclo de atualização, com diagnóstico do estado real do código e definição explícita de escopo.

Este documento deve ser utilizado como referência inicial para recuperar o contexto do projeto, sem tratar ocorrências não reproduzidas ou melhorias ainda não implementadas como problemas confirmados.
