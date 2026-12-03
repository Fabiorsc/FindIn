import os
import re
import warnings
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import docx
import openpyxl
from pypdf import PdfReader

# Silencia avisos do openpyxl
warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

NUM_THREADS = (os.cpu_count() or 1) * 2

def _ler_texto_plano(caminho, cancel_event=None):
    linhas = []
    with open(caminho, "r", encoding="utf-8", errors="ignore") as f:
        for num, linha in enumerate(f, start=1):
            if cancel_event and cancel_event.is_set():
                break
            if linha.strip():
                linhas.append((num, linha.strip()))
    return linhas

def _ler_docx(caminho, cancel_event=None):
    linhas = []
    doc = docx.Document(caminho)
    for num, p in enumerate(doc.paragraphs, start=1):
        if cancel_event and cancel_event.is_set():
            break
        if p.text.strip():
            linhas.append((num, p.text.strip()))
    return linhas

def _ler_xlsx(caminho, cancel_event=None):
    linhas = []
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
                    linhas.append((num_linha, texto_linha))
                    num_linha += 1
    finally:
        wb.close()
    return linhas

def _ler_pdf(caminho, cancel_event=None):
    linhas = []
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
                    linhas.append((num_pagina, f"[Pág. {num_pagina}] {linha.strip()}"))
    return linhas

def _buscar_em_arquivo(caminho_arquivo, termo_busca, cancel_event=None):
    resultados = []
    ext = caminho_arquivo.suffix.lower()

    try:
        if cancel_event and cancel_event.is_set():
            return resultados
        if caminho_arquivo.stat().st_size > 30 * 1024 * 1024:  # > 30MB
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
                resultados.append({
                    "arquivo": str(caminho_arquivo),
                    "linha": num_linha,
                    "conteudo": linha
                })

    except Exception:
        pass

    return resultados

def buscar_texto_paralelo(caminho_alvo, termo_busca, extensao="*", callback_progresso=None, cancel_event=None):
    caminho = Path(caminho_alvo)
    if not caminho.exists():
        return [], False

    # Se for um arquivo individual:
    if caminho.is_file():
        if callback_progresso:
            callback_progresso(1, 1)
        resultados = _buscar_em_arquivo(caminho, termo_busca, cancel_event)
        return resultados, bool(cancel_event and cancel_event.is_set())

    # Se for um diretório:
    padrao = f"*.{extensao}" if extensao != "*" else "*"
    arquivos = [
        p for p in caminho.rglob(padrao) 
        if p.is_file() and not p.name.startswith("~$")
    ]

    total_arquivos = len(arquivos)
    todos_resultados = []
    processados = 0
    foi_cancelado = False

    if total_arquivos == 0:
        return [], False

    with ThreadPoolExecutor(max_workers=NUM_THREADS) as executor:
        futures = {executor.submit(_buscar_em_arquivo, arq, termo_busca, cancel_event): arq for arq in arquivos}
        
        for future in as_completed(futures):
            # Verifica se o utilizador pediu para cancelar
            if cancel_event and cancel_event.is_set():
                foi_cancelado = True
                # Cancela as buscas que ainda aguardam na fila. As que já começaram continuam até terminar.
                # Ao sair do with, o programa aguarda essas buscas em andamento, mas seus resultados não são recolhidos.
                executor.shutdown(wait=False, cancel_futures=True)
                break

            res = future.result()
            if re.search(re.escape(termo_busca), futures[future].name, re.IGNORECASE):
                todos_resultados.append({"arquivo": str(futures[future]), "linha": "Nome", "conteudo": "Correspondência encontrada no nome do arquivo"})
            if res:
                todos_resultados.extend(res)
            
            processados += 1
            
            if callback_progresso:
                callback_progresso(processados, total_arquivos)

    return todos_resultados, foi_cancelado