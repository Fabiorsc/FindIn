
import math
import multiprocessing
import os
import queue
import re
import threading
import time
from pathlib import Path

from search_file import search_content, excluded_files


# NUM_MAX_TAREFAS = (os.cpu_count() or 1) * 2

NUM_MAX_TAREFAS = (os.cpu_count() or 1) * 2
NUM_VAGAS_RESERVADAS_THREADS = max(1, math.ceil(NUM_MAX_TAREFAS * 0.15))
NUM_MAX_PROCESSOS = NUM_MAX_TAREFAS - NUM_VAGAS_RESERVADAS_THREADS
TEMPO_LIMITE_CANCELAMENTO = 1


def _executar_tarefa(id_tarefa, arquivo, termo_busca, cancel_event, fila_retorno):
    caminho_original = str(Path(arquivo).resolve())

    try:
        retorno = search_content(arquivo, termo_busca, cancel_event)
        if cancel_event.is_set():
            return
        avisos_validacao = []

        if not isinstance(retorno, dict):
            retorno = {}
            avisos_validacao.append("A função de pesquisa retornou uma estrutura inválida.")

        arquivo_retorno = retorno.get("arquivo")
        try:
            arquivo_retorno_valido = isinstance(arquivo_retorno, str) and bool(arquivo_retorno.strip()) and str(Path(arquivo_retorno).resolve()) == caminho_original
        except (OSError, RuntimeError, ValueError):
            arquivo_retorno_valido = False
        if not arquivo_retorno_valido:
            avisos_validacao.append("A identificação do arquivo retornada pela função de pesquisa era inválida ou divergente. Foi utilizado o caminho original da tarefa.")

        resultados = retorno.get("resultados")
        if not isinstance(resultados, list):
            resultados = []
            avisos_validacao.append("O campo de resultados não contém uma lista válida.")
        else:
            resultados_validos = []
            for item in resultados:
                if not isinstance(item, dict) or not isinstance(item.get("linha"), (int, str)) or not isinstance(item.get("conteudo"), str):
                    avisos_validacao.append("Um resultado individual apresentou estrutura inválida e foi descartado.")
                    continue
                item_validado = item.copy()
                item_validado["arquivo"] = caminho_original
                resultados_validos.append(item_validado)
            resultados = resultados_validos

        erro_retorno = retorno.get("erro")
        if erro_retorno is not None and not isinstance(erro_retorno, str):
            erro_retorno = None
            avisos_validacao.append("O campo de erro retornado apresentou um valor inválido e foi ignorado.")

        tipo_erro = retorno.get("tipo_erro")
        if tipo_erro is not None and not isinstance(tipo_erro, str):
            tipo_erro = None
            avisos_validacao.append("O tipo de erro retornado apresentou um valor inválido e foi ignorado.")

        retorno = {"arquivo": caminho_original, "resultados": resultados, "erro": erro_retorno, "avisos_validacao": avisos_validacao}
        if tipo_erro:
            retorno["tipo_erro"] = tipo_erro

    except BaseException as erro:
        retorno = {"arquivo": caminho_original, "resultados": [], "erro": f"{type(erro).__name__}: {erro}", "tipo_erro": "execucao", "avisos_validacao": []}

    if cancel_event.is_set():
        return

    try:
        fila_retorno.put({"id": id_tarefa, "retorno": retorno})
    except Exception:
        if not cancel_event.is_set():
            raise


def _tipo_execucao(arquivo):
    return "process" if Path(arquivo).suffix.lower() in (".xlsx", ".pdf") else "thread"


def _listar_arquivos(caminho, extensao, cancel_event, callback_progresso, erros):
    caminho = Path(caminho)
    total_lidos = 0

    def registrar_erro(erro):
        erros.append({"arquivo": str(erro.filename or caminho), "erro": f"{type(erro).__name__}: {erro}", "tipo_erro": "enumeracao"})

    if caminho.is_file():
        if not caminho.name.startswith("~$"):
            if callback_progresso:
                callback_progresso("lidos", 1)
            yield caminho
        return

    padrao = f"*.{extensao}" if extensao != "*" else "*"

    for diretorio, subdiretorios, arquivos in os.walk(caminho, onerror=registrar_erro):
        if cancel_event.is_set():
            return

        for nome_arquivo in arquivos:
            if cancel_event.is_set():
                return

            arquivo = Path(diretorio) / nome_arquivo

            if nome_arquivo.startswith("~$"):
                continue

            if extensao != "*" and arquivo.suffix.lower() != f".{extensao.lower()}":
                continue

            total_lidos += 1

            if callback_progresso:
                callback_progresso("lidos", total_lidos)

            yield arquivo


def gerenciar_busca(caminho_alvo, termo_busca, extensao="*", callback_progresso=None, cancel_event=None):
    caminho = Path(caminho_alvo)

    if not caminho.exists():
        return [], [], False

    evento_cancelamento = cancel_event or threading.Event()
    contexto = multiprocessing.get_context("spawn")
    gerenciador_fila = None
    fila_retorno = None

    arquivos_processos_pendentes = []
    tarefas_ativas = {}
    retornos_pendentes = {}
    resultados = []
    resultados_erros_pendentes = []
    erros = []
    proximo_id = 0
    processados = 0
    total_ocorrencias = 0
    fim_lista = False
    cancelamento_inicio = None

    arquivos = iter(_listar_arquivos(caminho, extensao, evento_cancelamento, callback_progresso, erros))
    def iniciar_tarefa(arquivo):
        nonlocal proximo_id

        if evento_cancelamento.is_set():
            return False

        id_tarefa = proximo_id
        proximo_id += 1
        tipo = _tipo_execucao(arquivo)
        evento = contexto.Event() if tipo == "process" else threading.Event()
        caminho_arquivo = str(arquivo.resolve())
        argumentos = (id_tarefa, caminho_arquivo, termo_busca, evento, fila_retorno)

        if tipo == "process":
            executor = contexto.Process(target=_executar_tarefa, args=argumentos)
        else:
            executor = threading.Thread(target=_executar_tarefa, args=argumentos, daemon=True)

        executor.start()
        tarefas_ativas[id_tarefa] = {"arquivo": caminho_arquivo, "tipo": tipo, "executor": executor, "cancel_event": evento}
        retornos_pendentes[id_tarefa] = {"arquivo": caminho_arquivo}
        return True

    def registrar_erro_tarefa(arquivo, mensagem, tipo_erro="execucao", adiar_exibicao=False):
        erros.append({"arquivo": arquivo, "erro": mensagem, "tipo_erro": tipo_erro})
        descricao = "Erro de leitura" if tipo_erro == "leitura" else "Falha na execução da tarefa"
        item_erro = {"arquivo": arquivo, "linha": "Erro", "conteudo": f"{descricao}: {mensagem}", "erro": True}
        if adiar_exibicao:
            resultados_erros_pendentes.append(item_erro)
        else:
            resultados.append(item_erro)

    def registrar_retorno(retorno):
        nonlocal processados, total_ocorrencias

        inicio_novos_resultados = len(resultados)
        arquivo = retorno["arquivo"]

        if retorno.get("erro"):
            registrar_erro_tarefa(arquivo, retorno["erro"], retorno.get("tipo_erro", "leitura"))

        for aviso in retorno.get("avisos_validacao", []):
            resultados.append({"arquivo": arquivo, "linha": "Aviso de validação", "conteudo": aviso, "aviso_validacao": True})

        if re.search(re.escape(termo_busca), Path(arquivo).name, re.IGNORECASE):
            resultados.append({"arquivo": arquivo, "linha": "Nome", "conteudo": "Correspondência encontrada no nome do arquivo"})

        if retorno["resultados"]:
            resultados.extend(retorno["resultados"])

        novos_resultados = resultados[inicio_novos_resultados:]
        total_ocorrencias += sum(1 for item in novos_resultados if not item.get("erro") and not item.get("aviso_validacao"))

        if callback_progresso and novos_resultados:
            callback_progresso("resultados", novos_resultados)

        if callback_progresso:
            callback_progresso("ocorrencias", total_ocorrencias)

        processados += 1

        if callback_progresso:
            callback_progresso("processados", processados)

    def tratar_mensagem_retorno(mensagem):
        id_tarefa = mensagem.get("id")
        pendente = retornos_pendentes.get(id_tarefa)

        if pendente is None:
            erros.append({"arquivo": "Desconhecido", "erro": f"Retorno recebido com identificador desconhecido ou duplicado: {id_tarefa}"})
            return

        retorno = mensagem.get("retorno")

        if not isinstance(retorno, dict) or "arquivo" not in retorno or "resultados" not in retorno:
            retorno = {"arquivo": pendente["arquivo"], "resultados": [], "erro": "A tarefa enviou um retorno inválido.", "tipo_erro": "execucao"}

        retornos_pendentes.pop(id_tarefa)
        registrar_retorno(retorno)

    def drenar_fila_retorno():
        while True:
            try:
                mensagem = fila_retorno.get_nowait()
            except queue.Empty:
                break
            tratar_mensagem_retorno(mensagem)

    try:
        gerenciador_fila = contexto.Manager()
        fila_retorno = gerenciador_fila.Queue()

        while not fim_lista or tarefas_ativas or arquivos_processos_pendentes:
            agora = time.monotonic()

            if evento_cancelamento.is_set():
                if cancelamento_inicio is None:
                    cancelamento_inicio = agora
                for tarefa in tarefas_ativas.values():
                    tarefa["cancel_event"].set()
                fim_lista = True
                arquivos_processos_pendentes.clear()

            while len(tarefas_ativas) < NUM_MAX_TAREFAS:
                if evento_cancelamento.is_set():
                    break

                processos_ativos = sum(1 for tarefa in tarefas_ativas.values() if tarefa["tipo"] == "process")

                if arquivos_processos_pendentes and processos_ativos < NUM_MAX_PROCESSOS:
                    if not iniciar_tarefa(arquivos_processos_pendentes.pop(0)):
                        break
                    continue

                if fim_lista:
                    break

                try:
                    arquivo = next(arquivos)
                except StopIteration:
                    fim_lista = True
                    break

                if arquivo.suffix.lower() in excluded_files:
                    if re.search(re.escape(termo_busca), arquivo.name, re.IGNORECASE):
                        novo_resultado = {"arquivo": str(arquivo.resolve()), "linha": "Nome", "conteudo": "Correspondência encontrada no nome do arquivo"}
                        resultados.append(novo_resultado)
                        total_ocorrencias += 1
                        if callback_progresso:
                            callback_progresso("resultados", [novo_resultado])
                            callback_progresso("ocorrencias", total_ocorrencias)
                    processados += 1
                    if callback_progresso:
                        callback_progresso("processados", processados)
                    continue
                if _tipo_execucao(arquivo) == "process" and processos_ativos >= NUM_MAX_PROCESSOS:
                    arquivos_processos_pendentes.append(arquivo)
                    continue

                if not iniciar_tarefa(arquivo):
                    break

            try:
                mensagem = fila_retorno.get(timeout=0.05)
                tratar_mensagem_retorno(mensagem)
            except queue.Empty:
                pass

            tarefas_concluidas = {}

            for id_tarefa, tarefa in list(tarefas_ativas.items()):
                executor = tarefa["executor"]

                if not executor.is_alive():
                    executor.join()
                    tarefas_ativas.pop(id_tarefa)
                    tarefas_concluidas[id_tarefa] = tarefa

            agora = time.monotonic()

            if cancelamento_inicio is not None and agora - cancelamento_inicio >= TEMPO_LIMITE_CANCELAMENTO:
                for id_tarefa, tarefa in list(tarefas_ativas.items()):
                    executor = tarefa["executor"]

                    if executor.is_alive():
                        tarefas_ativas.pop(id_tarefa)
                        pendente = retornos_pendentes.pop(id_tarefa, None)
                        if pendente is not None:
                            descricao_executor = "Processo" if tarefa["tipo"] == "process" else "Thread"
                            registrar_erro_tarefa(pendente["arquivo"], f"{descricao_executor} abandonado após exceder o tempo limite de cancelamento. A execução foi sinalizada para não publicar retorno.", adiar_exibicao=True)
                            processados += 1
                            if callback_progresso:
                                callback_progresso("processados", processados)
                    else:
                        executor.join()
                        tarefas_ativas.pop(id_tarefa)
                        tarefas_concluidas[id_tarefa] = tarefa

            drenar_fila_retorno()

            for id_tarefa, tarefa in tarefas_concluidas.items():
                pendente = retornos_pendentes.pop(id_tarefa, None)

                if pendente is not None:
                    if evento_cancelamento.is_set():
                        erro = "Busca cancelada antes do recebimento do retorno da tarefa."
                    elif tarefa["tipo"] == "process":
                        erro = f"Processo encerrado sem enviar o retorno da tarefa. Código de saída: {tarefa['executor'].exitcode}"
                    else:
                        erro = "Thread encerrada sem enviar o retorno da tarefa."

                    registrar_erro_tarefa(pendente["arquivo"], erro, adiar_exibicao=True)
                    processados += 1

                    if callback_progresso:
                        callback_progresso("processados", processados)

            if (cancelamento_inicio is not None or fim_lista) and not tarefas_ativas and not arquivos_processos_pendentes:
                drenar_fila_retorno()

                for id_tarefa, pendente in list(retornos_pendentes.items()):
                    erro = "Busca cancelada antes do recebimento do retorno da tarefa." if evento_cancelamento.is_set() else "Executor encerrou sem enviar o retorno da tarefa."
                    registrar_erro_tarefa(pendente["arquivo"], erro, adiar_exibicao=True)
                    processados += 1

                    if callback_progresso:
                        callback_progresso("processados", processados)

                    retornos_pendentes.pop(id_tarefa)

                break

    except Exception as erro:
        erros.append({"arquivo": str(caminho), "erro": f"Falha na infraestrutura de execução ou comunicação da fila: {type(erro).__name__}: {erro}"})
        evento_cancelamento.set()
        for tarefa in tarefas_ativas.values():
            tarefa["cancel_event"].set()

    finally:
        if evento_cancelamento.is_set():
            try:
                next(arquivos)
            except StopIteration:
                pass

        if tarefas_ativas:
            evento_cancelamento.set()
            for tarefa in tarefas_ativas.values():
                tarefa["cancel_event"].set()

            for tarefa in tarefas_ativas.values():
                executor = tarefa["executor"]
                executor.join(timeout=TEMPO_LIMITE_CANCELAMENTO)

        if fila_retorno is not None:
            try:
                drenar_fila_retorno()
            except Exception as erro:
                erros.append({"arquivo": str(caminho), "erro": f"Falha ao receber retornos durante o encerramento: {type(erro).__name__}: {erro}"})

        for id_tarefa, pendente in list(retornos_pendentes.items()):
            registrar_erro_tarefa(pendente["arquivo"], "Tarefa encerrada sem que seu retorno fosse recebido.", adiar_exibicao=True)
            retornos_pendentes.pop(id_tarefa)

        if gerenciador_fila is not None:
            try:
                gerenciador_fila.shutdown()
            except Exception as erro:
                erros.append({"arquivo": str(caminho), "erro": f"Falha ao encerrar o gerenciador da fila: {type(erro).__name__}: {erro}"})

    inicio_resultados_finais = len(resultados)
    resultados.extend(resultados_erros_pendentes)

    for erro in erros:
        if erro.get("tipo_erro") == "enumeracao":
            resultados.append({"arquivo": erro["arquivo"], "linha": "Erro na enumeração", "conteudo": f"Falha ao enumerar diretório: {erro['erro']}", "erro": True})

    if callback_progresso and len(resultados) > inicio_resultados_finais:
        callback_progresso("resultados", resultados[inicio_resultados_finais:])

    return resultados, erros, evento_cancelamento.is_set()