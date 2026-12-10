# FindIn — Busca de Conteúdo

![Python Version](https://img.shields.io/badge/python-3.14.4-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Brand](https://img.shields.io/badge/developed%20by-Devbrax-orange)

**FindIn** é uma aplicação desktop para Windows, desenvolvida em Python e Tkinter, que permite localizar palavras e trechos de texto em arquivos individuais ou em diretórios inteiros.

A busca pode considerar tanto o **conteúdo dos arquivos** quanto seus **nomes**, facilitando a localização de documentos mesmo quando o usuário não sabe exatamente onde estão armazenados.

---

## Download

O FindIn pode ser utilizado no Windows sem instalar Python ou configurar dependências.

Acesse a página de [Releases](../../releases) para baixar a versão desejada:

- **FindIn.exe (onefile):** aplicativo distribuído em um único executável.
- **FindIn-onedir.zip (onedir):** aplicativo distribuído em uma pasta com seus arquivos de execução. Extraia o ZIP antes de executar o programa.

---

## Funcionalidades

### Busca em arquivos e diretórios

- **Busca em arquivo:** permite selecionar um arquivo individual para pesquisar seu conteúdo.
- **Busca em pasta:** percorre recursivamente os diretórios e subdiretórios.
- **Busca pelo nome do arquivo:** localiza arquivos cujo nome contenha o termo pesquisado.
- **Busca sem distinção entre maiúsculas e minúsculas.**
- **Resultados com caminho completo:** apresenta o nome do arquivo, a pasta, a linha ou referência e o trecho correspondente.

### Formatos e filtros

Os filtros da interface contemplam os seguintes formatos:

| Grupo | Extensões |
|---|---|
| PDF | .pdf |
| Word | .docx |
| Excel | .xlsx |
| Texto | .txt, .log, .py, .json, .csv |
| Todos os arquivos | * |

O aplicativo também possui um filtro para todos os arquivos. Nesse modo, arquivos de formatos não reconhecidos como texto ou documentos suportados podem ser encontrados pelo nome, mas não necessariamente terão seu conteúdo interpretado corretamente.

Arquivos temporários do Microsoft Office iniciados por `~$` são ignorados.

### Leitura do conteúdo

- **TXT, LOG, PY, JSON e CSV:** leitura textual.
- **DOCX:** leitura dos parágrafos do documento.
- **XLSX:** leitura das células preenchidas das planilhas, identificando a planilha correspondente.
- **PDF:** extração de texto das páginas, com identificação da página nos resultados.

Arquivos com mais de **30 MB** não são submetidos à leitura de conteúdo.

Os formatos antigos **DOC e XLS** não fazem parte dos filtros de formatos oficialmente suportados. Caso sejam encontrados no modo de busca por todos os arquivos, o FindIn realiza uma tentativa de busca textual diretamente no conteúdo binário. Se encontrar uma correspondência, apresenta um aviso informando que os dados podem estar incorretos ou incompletos. Esse procedimento não equivale à leitura estruturada de documentos Word ou planilhas Excel.

### Processamento e desempenho

- **Processamento concorrente:** utiliza múltiplas threads e processos para executar tarefas em paralelo.
- **Distribuição por formato:** arquivos PDF e XLSX são processados em processos independentes; os demais arquivos são direcionados a threads.
- **Dimensionamento automático:** a capacidade máxima de tarefas considera a quantidade de núcleos de processamento disponíveis.
- **Enumeração independente:** uma thread dedicada percorre os diretórios e disponibiliza os arquivos para processamento.
- **Atualização assíncrona:** a interface recebe atualizações de progresso e resultados sem executar a leitura dos arquivos na thread gráfica.
- **Cancelamento:** permite interromper uma busca em andamento.

### Interface e resultados

- Histórico das últimas pesquisas, com até dez locais e dez termos armazenados.
- Indicadores de progresso, quantidade de arquivos lidos e processados e tempo decorrido.
- Resultados apresentados em tabela, com indicação de erros e avisos.
- Duplo clique em um resultado para abrir o arquivo associado.
- Menu de contexto com opções para abrir o arquivo ou localizá-lo no Windows Explorer.
- Exibição do caminho completo do arquivo ao posicionar o mouse sobre o resultado.

---

## Tecnologias utilizadas

| Tecnologia | Utilização |
|---|---|
| Python | Linguagem principal |
| Tkinter / ttk | Interface gráfica |
| threading | Execução concorrente por threads |
| multiprocessing | Execução concorrente por processos |
| queue | Comunicação e troca de resultados |
| python-docx | Leitura de documentos DOCX |
| openpyxl | Leitura de planilhas XLSX |
| pypdf | Extração de texto de arquivos PDF |
| PyInstaller | Geração dos executáveis |

---

## Executar pelo código-fonte

### Pré-requisitos

- Windows.
- Python 3.14.4 (versão utilizada no desenvolvimento e na geração da última distribuição).
- Git, para clonar o repositório.

### Instalação

1. Clone o repositório:

~~~bash
git clone https://github.com/Fabiorsc/FindIn.git
~~~

2. Acesse a pasta do projeto:

~~~bash
cd FindIn
~~~

3. Crie e ative um ambiente virtual:

~~~bash
python -m venv .venv
.venv\\Scripts\\activate
~~~

4. Instale as dependências:

~~~bash
python -m pip install -r requirements.txt
~~~

5. Execute a aplicação:

~~~bash
python main.py
~~~

---

## Gerar o executável

O repositório contém o arquivo de configuração `FindIn.spec` para geração da versão onefile com PyInstaller.

Com o ambiente virtual ativado e as dependências instaladas, execute:

~~~bash
python -m PyInstaller --clean --noconfirm FindIn.spec
~~~

O executável será gerado na pasta `dist`.

A versão onedir é uma modalidade adicional de distribuição disponibilizada nas Releases do projeto.

---

## Licença

Este projeto está licenciado sob a [MIT License](LICENSE).

---

## Contato e suporte

Desenvolvido por **DevBrax Software**.

- E-mail: devbrax.software@gmail.com
- GitHub: https://github.com/Fabiorsc
- Repositório: https://github.com/Fabiorsc/FindIn
