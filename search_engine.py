
# import os
# from queue import Queue, Empty
# import re
# import time
# from pathlib import Path
# from threading import Thread, Lock
# from concurrent.futures import ThreadPoolExecutor
# import multiprocessing

# from search_file import _buscar_em_arquivo#, _executar_xlsx_processo
# from search_management import gerenciar_busca


# NUM_THREADS = (os.cpu_count() or 1) #* 2
# NUM_PROCESSOS_XLSX = 5


# def produzir_arquivos(caminho, padrao, fila_arquivos, fim_descoberta, contador_lidos, lock_lidos, callback_progresso=None, cancel_event=None):
#     try:
#         for arquivo in caminho.rglob(padrao):
#             if cancel_event and cancel_event.is_set():
#                 break
#             if arquivo.is_file() and not arquivo.name.startswith("~$"):
#                 fila_arquivos.put(arquivo)
#                 with lock_lidos:
#                     contador_lidos[0] += 1
#                     lidos = contador_lidos[0]
#                 if callback_progresso:
#                     callback_progresso("lidos", lidos)
#     finally:
#         fila_arquivos.put(fim_descoberta)


# def _iniciar_processo_xlsx(arquivo, termo_busca, processos, contexto, cancel_event):
#     conexao_leitura, conexao_escrita = contexto.Pipe(duplex=False)
#     processo = contexto.Process(target=_executar_xlsx_processo, args=(conexao_escrita, str(arquivo), termo_busca, cancel_event), daemon=True)
#     processo.start()
#     conexao_escrita.close()
#     processos[processo] = (arquivo, conexao_leitura)


# def enviar_arquivos(limite, fila_arquivos, fim_descoberta, executor, futures, processos, arquivos_xlsx_pendentes, termo_busca, contexto, cancel_event, cancel_event_processos):
#     enviados = 0

#     while arquivos_xlsx_pendentes and len(processos) < NUM_PROCESSOS_XLSX and enviados < limite and not (cancel_event and cancel_event.is_set()):
#         arquivo = arquivos_xlsx_pendentes.pop(0)
#         _iniciar_processo_xlsx(arquivo, termo_busca, processos, contexto, cancel_event_processos)
#         enviados += 1

#     while enviados < limite and not (cancel_event and cancel_event.is_set()):
#         try:
#             arquivo = fila_arquivos.get(timeout=0.01) if enviados == 0 else fila_arquivos.get_nowait()
#         except Empty:
#             break

#         if arquivo is fim_descoberta:
#             return enviados, True

#         if arquivo.suffix.lower() == ".xlsx":
#             if len(processos) < NUM_PROCESSOS_XLSX:
#                 _iniciar_processo_xlsx(arquivo, termo_busca, processos, contexto, cancel_event_processos)
#                 enviados += 1
#             else:
#                 arquivos_xlsx_pendentes.append(arquivo)
#         else:
#             future = executor.submit(_buscar_em_arquivo, arquivo, termo_busca, cancel_event)
#             futures[future] = arquivo
#             enviados += 1

#     return enviados, False


# def buscar_texto_paralelo(caminho_alvo, termo_busca, extensao="*", callback_progresso=None, cancel_event=None):
#     caminho = Path(caminho_alvo)
#     if not caminho.exists():
#         return [], False
#     if caminho.is_file():
#         return buscar_em_arquivo(caminho, termo_busca, callback_progresso, cancel_event)
#     return buscar_em_pasta(caminho, termo_busca, extensao, callback_progresso, cancel_event)


# from search_management import gerenciar_busca

# def buscar_texto_paralelo(caminho_alvo, termo_busca, extensao="*", callback_progresso=None, cancel_event=None):
#     return gerenciar_busca(caminho_alvo, termo_busca, extensao, callback_progresso, cancel_event)



# def buscar_em_arquivo(caminho, termo_busca, callback_progresso=None, cancel_event=None):
#     if callback_progresso:
#         callback_progresso("lidos", 1)
#     resultados = _buscar_em_arquivo(caminho, termo_busca, cancel_event)
#     if callback_progresso:
#         callback_progresso("processados", 1)
#     return resultados, bool(cancel_event and cancel_event.is_set())


# def buscar_em_pasta(caminho, termo_busca, extensao="*", callback_progresso=None, cancel_event=None):
#     padrao = f"*.{extensao}" if extensao != "*" else "*"
#     fila_arquivos = Queue()
#     fim_descoberta = object()
#     contador_lidos = [0]
#     lock_lidos = Lock()
#     descoberta_concluida = False

#     produtor = Thread(target=produzir_arquivos, args=(caminho, padrao, fila_arquivos, fim_descoberta, contador_lidos, lock_lidos, callback_progresso, cancel_event), daemon=True)
#     produtor.start()

#     todos_resultados = []
#     futures = {}
#     processos = {}
#     arquivos_xlsx_pendentes = []
#     processados = 0
#     enviados_inicialmente = 0
#     carga_inicial = NUM_THREADS * 2
#     executor = ThreadPoolExecutor(max_workers=NUM_THREADS)
#     contexto = multiprocessing.get_context("spawn")
#     cancel_event_processos = contexto.Event()

#     try:
#         while True:
#             if cancel_event and cancel_event.is_set():
#                 cancel_event_processos.set()
#                 for future in futures:
#                     future.cancel()
#                 break

#             if not descoberta_concluida:
#                 if enviados_inicialmente < carga_inicial:
#                     enviados, descoberta_concluida = enviar_arquivos(carga_inicial - enviados_inicialmente, fila_arquivos, fim_descoberta, executor, futures, processos, arquivos_xlsx_pendentes, termo_busca, contexto, cancel_event, cancel_event_processos)
#                     enviados_inicialmente += enviados
#                 else:
#                     aguardando = sum(1 for future in futures if not future.done() and not future.running())
#                     vagas = max(0, NUM_THREADS - aguardando)
#                     if vagas:
#                         enviados, descoberta_concluida = enviar_arquivos(vagas, fila_arquivos, fim_descoberta, executor, futures, processos, arquivos_xlsx_pendentes, termo_busca, contexto, cancel_event, cancel_event_processos)

#             elif arquivos_xlsx_pendentes and len(processos) < NUM_PROCESSOS_XLSX:
#                 enviar_arquivos(NUM_PROCESSOS_XLSX - len(processos), fila_arquivos, fim_descoberta, executor, futures, processos, arquivos_xlsx_pendentes, termo_busca, contexto, cancel_event, cancel_event_processos)

#             concluidos = [future for future in futures if future.done()]

#             for future in concluidos:
#                 if cancel_event and cancel_event.is_set():
#                     break

#                 arquivo = futures.pop(future)
#                 res = future.result()

#                 if re.search(re.escape(termo_busca), arquivo.name, re.IGNORECASE):
#                     todos_resultados.append({"arquivo": str(arquivo), "linha": "Nome", "conteudo": "Correspondência encontrada no nome do arquivo"})

#                 if res:
#                     todos_resultados.extend(res)

#                 processados += 1

#             processos_concluidos = [processo for processo in processos if not processo.is_alive()]

#             for processo in processos_concluidos:
#                 arquivo, conexao = processos.pop(processo)
#                 processo.join()

#                 try:
#                     res = conexao.recv() if conexao.poll() else []
#                 except (EOFError, OSError):
#                     res = []

#                 conexao.close()

#                 if isinstance(res, dict) and "erro" in res:
#                     print(f"Erro no processo XLSX ({arquivo}): {res['erro']}")
#                     res = []

#                 if re.search(re.escape(termo_busca), arquivo.name, re.IGNORECASE):
#                     todos_resultados.append({"arquivo": str(arquivo), "linha": "Nome", "conteudo": "Correspondência encontrada no nome do arquivo"})

#                 if res:
#                     todos_resultados.extend(res)

#                 processados += 1

#             if callback_progresso:
#                 callback_progresso("processados", processados)

#             if cancel_event and cancel_event.is_set():
#                 break

#             if descoberta_concluida and not futures and not processos and not arquivos_xlsx_pendentes:
#                 break

#             if not concluidos and not processos_concluidos:
#                 time.sleep(0.005)

#     finally:
#         if cancel_event and cancel_event.is_set():
#             cancel_event_processos.set()

#         executor.shutdown(wait=not bool(cancel_event and cancel_event.is_set()), cancel_futures=True)

#         for processo, (_, conexao) in list(processos.items()):
#             if processo.is_alive():
#                 processo.join(timeout=1)
#             if processo.is_alive():
#                 processo.terminate()
#                 processo.join()
#             conexao.close()

#         if produtor.is_alive():
#             produtor.join(timeout=0.2 if cancel_event and cancel_event.is_set() else None)

#     foi_cancelado = bool(cancel_event and cancel_event.is_set())
#     return todos_resultados, foi_cancelado
