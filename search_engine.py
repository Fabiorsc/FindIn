import os
from queue import Queue, Empty, Full
import re
from threading import Thread, Lock
import time
import warnings
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import docx
import openpyxl
from pypdf import PdfReader

# Silencia avisos do openpyxl
warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

NUM_THREADS = (os.cpu_count() or 1) * 2

# def _ler_texto_plano(caminho, cancel_event=None):
#     linhas = []
#     with open(caminho, "r", encoding="utf-8", errors="ignore") as f:
#         for num, linha in enumerate(f, start=1):
#             if cancel_event and cancel_event.is_set():
#                 break
#             if linha.strip():
#                 linhas.append((num, linha.strip()))
#     return linhas


def _ler_texto_plano(caminho, cancel_event=None):
    with open(caminho, "r", encoding="utf-8", errors="ignore") as f:
        for num, linha in enumerate(f, start=1):
            if cancel_event and cancel_event.is_set():
                break
            if linha.strip():
                yield num, linha.strip()


# def _ler_docx(caminho, cancel_event=None):
#     linhas = []
#     doc = docx.Document(caminho)
#     for num, p in enumerate(doc.paragraphs, start=1):
#         if cancel_event and cancel_event.is_set():
#             break
#         if p.text.strip():
#             linhas.append((num, p.text.strip()))
#     return linhas


def _ler_docx(caminho, cancel_event=None):
    doc = docx.Document(caminho)
    for num, p in enumerate(doc.paragraphs, start=1):
        if cancel_event and cancel_event.is_set():
            break
        if p.text.strip():
            yield num, p.text.strip()


# def _ler_xlsx(caminho, cancel_event=None):
#     linhas = []
#     wb = openpyxl.load_workbook(caminho, data_only=True, read_only=True)
#     num_linha = 1
#     try:
#         for sheet_name in wb.sheetnames:
#             if cancel_event and cancel_event.is_set():
#                 break
#             ws = wb[sheet_name]
#             for row in ws.iter_rows(values_only=True):
#                 if cancel_event and cancel_event.is_set():
#                     break
#                 conteudo_celulas = [str(celula).strip() for celula in row if celula is not None and str(celula).strip()]
#                 if conteudo_celulas:
#                     texto_linha = f"[{sheet_name}] " + " | ".join(conteudo_celulas)
#                     linhas.append((num_linha, texto_linha))
#                     num_linha += 1
#     finally:
#         wb.close()
#     return linhas


def _ler_xlsx(caminho, cancel_event=None):
    wb = openpyxl.load_workbook(caminho, data_only=True, read_only=True)
    num_linha = 1
    try:
        for sheet_name in wb.sheetnames:
            if cancel_event and cancel_event.is_set():
                break
            ws = wb[sheet_name]
            for row in ws.iter_rows(values_only=True):
                if cancel_event and cancel_event.is_set():
                    break
                conteudo_celulas = [str(celula).strip() for celula in row if celula is not None and str(celula).strip()]
                if conteudo_celulas:
                    texto_linha = f"[{sheet_name}] " + " | ".join(conteudo_celulas)
                    yield num_linha, texto_linha
                    num_linha += 1
    finally:
        wb.close()


# def _ler_pdf(caminho, cancel_event=None):
#     linhas = []
#     reader = PdfReader(caminho)
#     for num_pagina, pagina in enumerate(reader.pages, start=1):
#         if cancel_event and cancel_event.is_set():
#             break
#         texto = pagina.extract_text()
#         if texto:
#             for linha in texto.split("\n"):
#                 if cancel_event and cancel_event.is_set():
#                     break
#                 if linha.strip():
#                     linhas.append((num_pagina, f"[Pág. {num_pagina}] {linha.strip()}"))
#     return linhas


def _ler_pdf(caminho, cancel_event=None):
    reader = PdfReader(caminho)
    for num_pagina, pagina in enumerate(reader.pages, start=1):
        if cancel_event and cancel_event.is_set():
            break
        texto = pagina.extract_text()
        if texto:
            for linha in texto.split("\n"):
                if cancel_event and cancel_event.is_set():
                    break
                if linha.strip():
                    yield num_pagina, f"[Pág. {num_pagina}] {linha.strip()}"


# def _buscar_em_arquivo(caminho_arquivo, termo_busca, cancel_event=None):
#     resultados = []
#     ext = caminho_arquivo.suffix.lower()

#     try:
#         if cancel_event and cancel_event.is_set():
#             return resultados
#         if caminho_arquivo.stat().st_size > 30 * 1024 * 1024:  # > 30MB
#             return resultados

#         if ext == ".docx":
#             linhas = _ler_docx(caminho_arquivo, cancel_event)
#         elif ext == ".xlsx":
#             linhas = _ler_xlsx(caminho_arquivo, cancel_event)
#         elif ext == ".pdf":
#             linhas = _ler_pdf(caminho_arquivo, cancel_event)
#         else:
#             linhas = _ler_texto_plano(caminho_arquivo, cancel_event)

#         for num_linha, linha in linhas:
#             if cancel_event and cancel_event.is_set():
#                 break
#             if re.search(re.escape(termo_busca), linha, re.IGNORECASE):
#                 resultados.append({
#                     "arquivo": str(caminho_arquivo),
#                     "linha": num_linha,
#                     "conteudo": linha
#                 })

#     except Exception:
#         pass

#     return resultados


def _buscar_em_arquivo(caminho_arquivo, termo_busca, cancel_event=None):
    resultados = []
    ext = caminho_arquivo.suffix.lower()
    try:
        if cancel_event and cancel_event.is_set():
            return resultados
        if caminho_arquivo.stat().st_size > 30 * 1024 * 1024:
            return resultados

        if ext == ".docx":
            linhas = _ler_docx(caminho_arquivo, cancel_event)
        elif ext == ".xlsx":
            linhas = _ler_xlsx(caminho_arquivo, cancel_event)
        elif ext == ".pdf":
            linhas = _ler_pdf(caminho_arquivo, cancel_event)
        else:
            linhas = _ler_texto_plano(caminho_arquivo, cancel_event)

        for num_linha, linha in linhas:
            if cancel_event and cancel_event.is_set():
                break
            if re.search(re.escape(termo_busca), linha, re.IGNORECASE):
                resultados.append({"arquivo": str(caminho_arquivo), "linha": num_linha, "conteudo": linha})

    except Exception:
        pass

    return resultados



def buscar_texto_paralelo(caminho_alvo, termo_busca, extensao="*", callback_progresso=None, cancel_event=None):
    caminho = Path(caminho_alvo)
    if not caminho.exists():
        return [], False

    if caminho.is_file():
        if callback_progresso:
            callback_progresso(1, 1)
        resultados = _buscar_em_arquivo(caminho, termo_busca, cancel_event)
        return resultados, bool(cancel_event and cancel_event.is_set())

    padrao = f"*.{extensao}" if extensao != "*" else "*"
    fila_arquivos = Queue(maxsize=NUM_THREADS * 2)
    fim_descoberta = object()
    contador_lidos = [0]
    lock_lidos = Lock()
    descoberta_concluida = [False]

    def produzir_arquivos():
        try:
            for arquivo in caminho.rglob(padrao):
                if cancel_event and cancel_event.is_set():
                    break
                if arquivo.is_file() and not arquivo.name.startswith("~$"):
                    while not (cancel_event and cancel_event.is_set()):
                        try:
                            fila_arquivos.put(arquivo, timeout=0.1)
                            with lock_lidos:
                                contador_lidos[0] += 1
                            break
                        except Full:
                            continue
        finally:
            while not (cancel_event and cancel_event.is_set()):
                try:
                    fila_arquivos.put(fim_descoberta, timeout=0.1)
                    break
                except Full:
                    continue

    produtor = Thread(target=produzir_arquivos, daemon=True)
    produtor.start()

    todos_resultados = []
    futures = set()
    arquivos_por_future = {}
    processados = 0
    enviados_inicialmente = 0
    carga_inicial = NUM_THREADS * 2
    ultimo_progresso = None
    executor = ThreadPoolExecutor(max_workers=NUM_THREADS)

    def enviar_arquivos(limite):
        nonlocal enviados_inicialmente
        enviados = 0

        while enviados < limite and not (cancel_event and cancel_event.is_set()):
            try:
                arquivo = fila_arquivos.get_nowait()
            except Empty:
                break

            if arquivo is fim_descoberta:
                descoberta_concluida[0] = True
                break

            future = executor.submit(_buscar_em_arquivo, arquivo, termo_busca, cancel_event)
            futures.add(future)
            arquivos_por_future[future] = arquivo
            enviados += 1
            enviados_inicialmente += 1

        return enviados

    try:
        while True:
            if cancel_event and cancel_event.is_set():
                for future in futures:
                    future.cancel()
                break

            # 1. Abastece o executor.
            if enviados_inicialmente < carga_inicial:
                enviar_arquivos(carga_inicial - enviados_inicialmente)
            else:
                aguardando = sum(1 for future in futures if not future.done() and not future.running())
                vagas = max(0, NUM_THREADS - aguardando)
                if vagas:
                    enviar_arquivos(vagas)

            # 2. Coleta os Futures concluídos.
            concluidos = [future for future in futures if future.done()]

            for future in concluidos:
                if cancel_event and cancel_event.is_set():
                    break

                arquivo = arquivos_por_future.pop(future)
                futures.remove(future)
                res = future.result()

                if re.search(re.escape(termo_busca), arquivo.name, re.IGNORECASE):
                    todos_resultados.append({"arquivo": str(arquivo), "linha": "Nome", "conteudo": "Correspondência encontrada no nome do arquivo"})

                if res:
                    todos_resultados.extend(res)

                processados += 1

            if callback_progresso:
                with lock_lidos:
                    lidos = contador_lidos[0]
                progresso_atual = (processados, lidos)
                if progresso_atual != ultimo_progresso:
                    callback_progresso(processados, lidos)
                    ultimo_progresso = progresso_atual

            if cancel_event and cancel_event.is_set():
                continue

            if descoberta_concluida[0] and fila_arquivos.empty() and not futures:
                break

            if not concluidos:
                time.sleep(0.005)

    finally:
        executor.shutdown(wait=not bool(cancel_event and cancel_event.is_set()), cancel_futures=True)
        if produtor.is_alive():
            produtor.join(timeout=0.2 if cancel_event and cancel_event.is_set() else None)

    foi_cancelado = bool(cancel_event and cancel_event.is_set())
    return todos_resultados, foi_cancelado

