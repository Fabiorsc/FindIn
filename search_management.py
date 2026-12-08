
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


def _executar_tarefa(id_tarefa, arquivo, termo_busca, cancel_event, fila_retorno):
    try:
        retorno = search_content(arquivo, termo_busca, cancel_event)
    except BaseException as erro:
        retorno = {"arquivo": str(Path(arquivo).resolve()), "resultados": [], "erro": f"{type(erro).__name__}: {erro}"}

    try:
        fila_retorno.put({"id": id_tarefa, "retorno": retorno})
    except Exception:
        pass


def _tipo_execucao(arquivo):
    return "process" if Path(arquivo).suffix.lower() in (".xlsx", ".pdf") else "thread"


def _listar_arquivos(caminho, extensao, cancel_event, callback_progresso):
    try:
        if caminho.is_file():
            if not caminho.name.startswith("~$"):
                if callback_progresso:
                    callback_progresso("lidos", 1)
                yield caminho
            return

        padrao = f"*.{extensao}" if extensao != "*" else "*"
        total_lidos = 0

        for arquivo in caminho.rglob(padrao):
            if cancel_event.is_set():
                return
            if arquivo.is_file() and not arquivo.name.startswith("~$"):
                total_lidos += 1
                if callback_progresso:
                    callback_progresso("lidos", total_lidos)
                yield arquivo

    except GeneratorExit:
        return


def gerenciar_busca(caminho_alvo, termo_busca, extensao="*", callback_progresso=None, cancel_event=None):
    caminho = Path(caminho_alvo)

    if not caminho.exists():
        return [], [], False

    evento_cancelamento = cancel_event or threading.Event()
    contexto = multiprocessing.get_context("spawn")
    fila_retorno = contexto.Queue()
    cancelamento_processos = contexto.Event()

    arquivos = iter(_listar_arquivos(caminho, extensao, evento_cancelamento, callback_progresso))
    arquivos_processos_pendentes = []
    tarefas_ativas = {}
    resultados = []
    erros = []
    proximo_id = 0
    processados = 0
    fim_lista = False
    cancelamento_inicio = None

    def iniciar_tarefa(arquivo):
        nonlocal proximo_id

        id_tarefa = proximo_id
        proximo_id += 1
        tipo = _tipo_execucao(arquivo) # Precess ou Thread
        evento = cancelamento_processos if tipo == "process" else evento_cancelamento
        argumentos = (id_tarefa, str(arquivo.resolve()), termo_busca, evento, fila_retorno)

        if tipo == "process":
            executor = contexto.Process(target=_executar_tarefa, args=argumentos)
        else:
            executor = threading.Thread(target=_executar_tarefa, args=argumentos, daemon=True)

        tarefas_ativas[id_tarefa] = {"arquivo": arquivo, "tipo": tipo, "executor": executor, "retorno_recebido": False, "fim": None}
        executor.start()

    def registrar_retorno(retorno):
        nonlocal processados

        arquivo = retorno["arquivo"]

        if retorno.get("erro"):
            erros.append({"arquivo": arquivo, "erro": retorno["erro"]})

        if re.search(re.escape(termo_busca), Path(arquivo).name, re.IGNORECASE):
            resultados.append({"arquivo": arquivo, "linha": "Nome", "conteudo": "Correspondência encontrada no nome do arquivo"})

        if retorno["resultados"]:
            resultados.extend(retorno["resultados"])

        processados += 1

        if callback_progresso:
            callback_progresso("processados", processados)

    try:
        while not fim_lista or tarefas_ativas or arquivos_processos_pendentes:
            if evento_cancelamento.is_set():
                if cancelamento_inicio is None:
                    cancelamento_inicio = time.monotonic()
                cancelamento_processos.set()
                fim_lista = True
                arquivos_processos_pendentes.clear()

            while len(tarefas_ativas) < NUM_MAX_TAREFAS:
                if evento_cancelamento.is_set():
                    break

                processos_ativos = sum(1 for tarefa in tarefas_ativas.values() if tarefa["tipo"] == "process")

                if arquivos_processos_pendentes and processos_ativos < NUM_MAX_PROCESSOS:
                    iniciar_tarefa(arquivos_processos_pendentes.pop(0))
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
                        resultados.append({"arquivo": str(arquivo.resolve()), "linha": "Nome", "conteudo": "Correspondência encontrada no nome do arquivo"})
                    processados += 1
                    if callback_progresso:
                        callback_progresso("processados", processados)
                    continue

                if _tipo_execucao(arquivo) == "process" and processos_ativos >= NUM_MAX_PROCESSOS:
                    arquivos_processos_pendentes.append(arquivo)
                    continue

                iniciar_tarefa(arquivo)

            try:
                mensagem = fila_retorno.get(timeout=0.05)
                id_tarefa = mensagem["id"]
                tarefa = tarefas_ativas.get(id_tarefa)

                if tarefa is not None:
                    tarefa["retorno_recebido"] = True
                    executor = tarefa["executor"]

                    if tarefa["tipo"] == "process":
                        executor.join()

                    registrar_retorno(mensagem["retorno"])
                    tarefas_ativas.pop(id_tarefa, None)

            except queue.Empty:
                pass

            agora = time.monotonic()
            tarefas_encerradas = []

            for id_tarefa, tarefa in tarefas_ativas.items():
                executor = tarefa["executor"]

                if not executor.is_alive():
                    if tarefa["fim"] is None:
                        tarefa["fim"] = agora
                    elif agora - tarefa["fim"] >= 0.5:
                        if tarefa["tipo"] == "process":
                            executor.join()
                        tarefas_encerradas.append(id_tarefa)

            for id_tarefa in tarefas_encerradas:
                tarefa = tarefas_ativas.pop(id_tarefa)

                if not evento_cancelamento.is_set():
                    erro = f"Processo encerrado sem retornar resultado. Código de saída: {tarefa['executor'].exitcode}" if tarefa["tipo"] == "process" else "Thread encerrada sem retornar resultado."
                    registrar_retorno({"arquivo": str(tarefa["arquivo"].resolve()), "resultados": [], "erro": erro})

            if cancelamento_inicio is not None and agora - cancelamento_inicio >= 1:
                for id_tarefa, tarefa in list(tarefas_ativas.items()):
                    if tarefa["tipo"] == "process":
                        executor = tarefa["executor"]
                        if executor.is_alive():
                            executor.terminate()
                        executor.join()
                        tarefas_ativas.pop(id_tarefa, None)

            if cancelamento_inicio is not None and not tarefas_ativas:
                break

    finally:
        cancelamento_processos.set()

        for tarefa in tarefas_ativas.values():
            executor = tarefa["executor"]
            if tarefa["tipo"] == "process":
                if executor.is_alive():
                    executor.terminate()
                executor.join()

        fila_retorno.close()
        fila_retorno.join_thread()

    return resultados, erros, evento_cancelamento.is_set()

# def gerenciar_busca(caminho_alvo, termo_busca, extensao="*", callback_progresso=None, cancel_event=None):
#     caminho = Path(caminho_alvo)

#     if not caminho.exists():
#         return [], False

#     evento_cancelamento = cancel_event or threading.Event()
#     contexto = multiprocessing.get_context("spawn")
#     fila_retorno = contexto.Queue()
#     cancelamento_processos = contexto.Event()

#     arquivos = iter(_listar_arquivos(caminho, extensao, evento_cancelamento, callback_progresso))
#     arquivos_processos_pendentes = []
#     tarefas_ativas = {}
#     resultados = []
#     proximo_id = 0
#     processados = 0
#     fim_lista = False
#     cancelamento_inicio = None

#     def iniciar_tarefa(arquivo):
#         nonlocal proximo_id

#         id_tarefa = proximo_id
#         proximo_id += 1
#         tipo = _tipo_execucao(arquivo)
#         evento = cancelamento_processos if tipo == "process" else evento_cancelamento
#         argumentos = (id_tarefa, str(arquivo.resolve()), termo_busca, evento, fila_retorno)

#         if tipo == "process":
#             executor = contexto.Process(target=_executar_tarefa, args=argumentos)
#         else:
#             executor = threading.Thread(target=_executar_tarefa, args=argumentos, daemon=True)

#         tarefas_ativas[id_tarefa] = {"arquivo": arquivo, "tipo": tipo, "executor": executor, "retorno_recebido": False, "fim": None}
#         executor.start()

#     def registrar_retorno(retorno):
#         nonlocal processados

#         arquivo = retorno["arquivo"]

#         if re.search(re.escape(termo_busca), Path(arquivo).name, re.IGNORECASE):
#             resultados.append({"arquivo": arquivo, "linha": "Nome", "conteudo": "Correspondência encontrada no nome do arquivo"})

#         if retorno["resultados"]:
#             resultados.extend(retorno["resultados"])

#         processados += 1

#         if callback_progresso:
#             callback_progresso("processados", processados)

#     try:
#         while not fim_lista or tarefas_ativas or arquivos_processos_pendentes:
#             if evento_cancelamento.is_set():
#                 if cancelamento_inicio is None:
#                     cancelamento_inicio = time.monotonic()
#                 cancelamento_processos.set()
#                 fim_lista = True
#                 arquivos_processos_pendentes.clear()

#             while len(tarefas_ativas) < NUM_MAX_TAREFAS:
#                 if evento_cancelamento.is_set():
#                     break

#                 processos_ativos = sum(1 for tarefa in tarefas_ativas.values() if tarefa["tipo"] == "process")

#                 if arquivos_processos_pendentes and processos_ativos < NUM_MAX_PROCESSOS:
#                     iniciar_tarefa(arquivos_processos_pendentes.pop(0))
#                     continue

#                 if fim_lista:
#                     break

#                 try:
#                     arquivo = next(arquivos)
#                 except StopIteration:
#                     fim_lista = True
#                     break

#                 if _tipo_execucao(arquivo) == "process" and processos_ativos >= NUM_MAX_PROCESSOS:
#                     arquivos_processos_pendentes.append(arquivo)
#                     continue

#                 iniciar_tarefa(arquivo)

#             try:
#                 mensagem = fila_retorno.get(timeout=0.05)
#                 id_tarefa = mensagem["id"]
#                 tarefa = tarefas_ativas.get(id_tarefa)

#                 if tarefa is not None:
#                     tarefa["retorno_recebido"] = True
#                     executor = tarefa["executor"]

#                     if tarefa["tipo"] == "process":
#                         executor.join()

#                     registrar_retorno(mensagem["retorno"])
#                     tarefas_ativas.pop(id_tarefa, None)

#             except queue.Empty:
#                 pass

#             agora = time.monotonic()
#             tarefas_encerradas = []

#             for id_tarefa, tarefa in tarefas_ativas.items():
#                 executor = tarefa["executor"]

#                 if not executor.is_alive():
#                     if tarefa["fim"] is None:
#                         tarefa["fim"] = agora
#                     elif agora - tarefa["fim"] >= 0.5:
#                         if tarefa["tipo"] == "process":
#                             executor.join()
#                         tarefas_encerradas.append(id_tarefa)

#             for id_tarefa in tarefas_encerradas:
#                 tarefa = tarefas_ativas.pop(id_tarefa)

#                 if not evento_cancelamento.is_set():
#                     erro = f"Processo encerrado sem retornar resultado. Código de saída: {tarefa['executor'].exitcode}" if tarefa["tipo"] == "process" else "Thread encerrada sem retornar resultado."
#                     registrar_retorno({"arquivo": str(tarefa["arquivo"].resolve()), "resultados": [], "erro": erro})

#             if cancelamento_inicio is not None and agora - cancelamento_inicio >= 1:
#                 for id_tarefa, tarefa in list(tarefas_ativas.items()):
#                     if tarefa["tipo"] == "process":
#                         executor = tarefa["executor"]
#                         if executor.is_alive():
#                             executor.terminate()
#                         executor.join()
#                         tarefas_ativas.pop(id_tarefa, None)

#             if cancelamento_inicio is not None and not tarefas_ativas:
#                 break

#     finally:
#         cancelamento_processos.set()

#         for tarefa in tarefas_ativas.values():
#             executor = tarefa["executor"]
#             if tarefa["tipo"] == "process":
#                 if executor.is_alive():
#                     executor.terminate()
#                 executor.join()

#         fila_retorno.close()
#         fila_retorno.join_thread()

#     return resultados, evento_cancelamento.is_set()
