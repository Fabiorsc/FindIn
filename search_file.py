import re
from pathlib import Path
import warnings

import docx
import openpyxl
from pypdf import PdfReader


warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
excluded_files = {".exe", ".dll", ".so", ".bin", ".pyc", ".class", ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".ico", 
                  ".mp3", ".wav", ".mp4", ".avi", ".mkv", ".mov", ".flv", ".wmv", ".zip", ".rar", ".7z", ".tar", ".gz", 
                  ".iso", ".dmg", ".pkg", ".db", ".dwg", ".tif", ".tiff", ".psd", ".ai", ".eps", ".indd", ".raw", ".heic", 
                  ".webp", ".svg", ".mpg", ".mpeg", ".m4v", ".flac", ".aac", ".m4a", ".ogg", ".opus", ".wma", ".mkv", 
                  ".vob", ".rm", ".swf", ".f4v", ".3gp", ".3g2", ".asf", ".divx", ".xvid", ".m2ts", ".mts", ".ts", ".mxf", 
                  ".vob", ".ogv", ".webm", ".dbf", ".mdb", }
AVISO_FORMATO_ANTIGO = "Formato antigo do Word/Excel. A pesquisa foi realizada diretamente no conteúdo binário do arquivo. Os dados apresentados podem estar incorretos ou incompletos."

def _ler_texto_plano(caminho, cancel_event=None):
    with open(caminho, "r", encoding="utf-8", errors="ignore") as f:
        for num, linha in enumerate(f, start=1):
            if cancel_event and cancel_event.is_set():
                break
            if linha.strip():
                yield num, linha.strip()


def _ler_docx(caminho, cancel_event=None):
    doc = docx.Document(caminho)
    for num, p in enumerate(doc.paragraphs, start=1):
        if cancel_event and cancel_event.is_set():
            break
        if p.text.strip():
            yield num, p.text.strip()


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


def _ler_pdf(caminho, cancel_event=None):
    with open(caminho, "rb") as arquivo:
        reader = PdfReader(arquivo)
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

def _ler_doc(caminho, cancel_event=None):
    yield from _ler_texto_plano(caminho, cancel_event)

def _ler_xls(caminho, cancel_event=None):
    yield from _ler_texto_plano(caminho, cancel_event)

def _buscar_em_arquivo(caminho_arquivo, termo_busca, cancel_event=None):
    resultados = []
    caminho_arquivo = Path(caminho_arquivo)

    if cancel_event and cancel_event.is_set():
        return resultados

    if caminho_arquivo.stat().st_size > 30 * 1024 * 1024:
        return resultados

    ext = caminho_arquivo.suffix.lower()

    if ext == ".docx":
        linhas = _ler_docx(caminho_arquivo, cancel_event)
    elif ext == ".xlsx":
        linhas = _ler_xlsx(caminho_arquivo, cancel_event)
    elif ext == ".pdf":
        linhas = _ler_pdf(caminho_arquivo, cancel_event)
    elif ext == ".doc":
        linhas = _ler_doc(caminho_arquivo, cancel_event)
    elif ext == ".xls":
        linhas = _ler_xls(caminho_arquivo, cancel_event)
    else:
        linhas = _ler_texto_plano(caminho_arquivo, cancel_event)

    formato_antigo = ext in (".doc", ".xls")

    for num_linha, linha in linhas:
        if cancel_event and cancel_event.is_set():
            break

        if re.search(re.escape(termo_busca), linha, re.IGNORECASE):
            if formato_antigo:
                resultados.append({"arquivo": str(caminho_arquivo), "linha": "Aviso", "conteudo": AVISO_FORMATO_ANTIGO, "aviso_binario": True})
                break

            resultados.append({"arquivo": str(caminho_arquivo), "linha": num_linha, "conteudo": linha})

    return resultados


def search_content(arquivo, termo_busca, cancel_event=None):
    caminho = str(Path(arquivo).resolve())

    try:
        resultados = _buscar_em_arquivo(Path(caminho), termo_busca, cancel_event)
        return {"arquivo": caminho, "resultados": resultados, "erro": None}
    except Exception as erro:
        return {"arquivo": caminho, "resultados": [], "erro": f"{type(erro).__name__}: {erro}"}
