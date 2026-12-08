import math
import multiprocessing
import os
import queue
import re
import threading
import time
from pathlib import Path

from search_file import search_content, excluded_files


NUM_MAX_TAREFAS = (os.cpu_count() or 1) * 2
NUM_VAGAS_RESERVADAS_THREADS = max(1, math.ceil(NUM_MAX_TAREFAS * 0.15))
NUM_MAX_PROCESSOS = NUM_MAX_TAREFAS - NUM_VAGAS_RESERVADAS_THREADS


def _executar_tarefa(id_tarefa, arquivo, termo_busca, cancel_event, fila_retorno):
    try:
        retorno = search_content(arquivo, termo_busca, cancel_event)
        if not isinstance(retorno, dict) or "arquivo" not in retorno or "resultados" not in retorno:
            raise TypeError("A função de pesquisa retornou um resultado inválido.")
    except BaseException as erro:
        retorno = {"arquivo": str(arquivo), "resultados": [], "erro": f"{type(erro).__name__}: {erro}"}

    fila_retorno.put({"id": id_tarefa, "retorno": retorno})


def _tipo_execucao(arquivo):
    return "process" if Path(arquivo).suffix.lower() in (".xlsx", ".pdf") else "thread"


def _listar_arquivos(caminho, extensao, cancel_event, callback_progresso, erros):
    caminho = Path(caminho)
    total_lidos = 0

    def registrar_erro(erro):
        erros.append({"arquivo": str(erro.filename or caminho), "erro": f"{type(erro).__name__}: {erro}"})

    if caminho.is_file():
        if not caminho.name.startswith("~$"):
            if callback_progresso:
                callback_progresso("lidos", 1)
            yield caminho
        return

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
    gerenciador_fila = contexto.Manager()
    fila_retorno = gerenciador_fila.Queue()
    cancelamento_processos = contexto.Event()

    arquivos_processos_pendentes = []
    tarefas_ativas = {}
    retornos_pendentes = {}
    resultados = []
    erros = []
    proximo_id = 0
    processados = 0
    fim_lista = False
    cancelamento_inicio = None

    arquivos = iter(_listar_arquivos(caminho, extensao, evento_cancelamento, callback_progresso, erros))

    def iniciar_tarefa(arquivo):
        nonlocal proximo_id
