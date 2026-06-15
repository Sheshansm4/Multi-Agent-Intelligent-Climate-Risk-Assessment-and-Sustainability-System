import glob
import gc
import os
import shutil
import sys
import time
import uuid
from typing import Iterable

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pdfplumber
from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import Chroma
from langchain_ollama import OllamaEmbeddings
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from utils.helpers import get_logger

logger = get_logger("RAG-Processor")

CHROMA_PATH = os.path.join(os.path.dirname(__file__), "chroma_db")
CHROMA_TMP_PATH = os.path.join(os.path.dirname(__file__), "chroma_db_tmp")
EMBED_MODEL = "nomic-embed-text"
OLLAMA_URL = "http://localhost:11434"
MAX_CHILD_CHUNKS_PER_PDF = 650
EMBED_BATCH_SIZE = 64
EMBED_RETRIES = 3


def list_cpcb_pdfs() -> list[str]:
    """Load both legacy and newly-added PDFs from project root."""
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    explicit = [
        "WQuality_River-Data-*.pdf",
        "Water_Quality_data_of_Med_Min_River_*.pdf",
        "Water_Quality_Drains_STPs__WTPs_*.pdf",
        "Water_Quality_Canals_*.pdf",
        "Water_pond_tanks_*.pdf",
        "NWMP_DATA_*.pdf",
    ]
    pdfs: set[str] = set()
    for pat in explicit:
        pdfs.update(glob.glob(os.path.join(root_dir, pat)))

    # Also include new official PDFs dropped in root.
    for p in glob.glob(os.path.join(root_dir, "*.pdf")):
        pdfs.add(p)

    return sorted(pdfs)


def get_source_type(filename: str) -> str:
    fn = filename.lower()
    if "cgwb" in fn or "ground water" in fn:
        return "Groundwater Resources"
    if "sewage" in fn or "stp" in fn:
        return "STP National Inventory"
    if "ncap" in fn or "guideline" in fn:
        return "NCAP Fund Guidelines"
    if "river" in fn:
        return "River"
    if "pond" in fn or "tank" in fn:
        return "Pond/Tank"
    if "canal" in fn:
        return "Canal"
    if "drain" in fn:
        return "Drain/STP"
    if "nwmp" in fn:
        return "National Monitoring"
    return "General Water Quality"


def _extract_year(filename: str) -> str:
    for y in ("2024", "2023", "2022", "2021", "2020"):
        if y in filename:
            return y
    return "unknown"


def _iter_parent_child_docs(pdf_path: str) -> Iterable:
    filename = os.path.basename(pdf_path)
    source_type = get_source_type(filename)
    year = _extract_year(filename)
    page_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1600,
        chunk_overlap=200,
        separators=["\n\n", "\n", ". ", " "],
        add_start_index=True,
    )
    child_splitter = RecursiveCharacterTextSplitter(
        chunk_size=320,
        chunk_overlap=60,
        separators=["\n\n", "\n", ". ", " "],
        add_start_index=True,
    )

    pages = PyPDFLoader(pdf_path).load()
    emitted = 0
    for pnum, page in enumerate(pages, start=1):
        parent_docs = page_splitter.split_documents([page])
        for parent_idx, parent_doc in enumerate(parent_docs):
            parent_id = f"{filename}|p{pnum}|parent{parent_idx}|{uuid.uuid4().hex[:8]}"
            parent_text = parent_doc.page_content
            child_docs = child_splitter.split_documents([parent_doc])
            for child_idx, child in enumerate(child_docs):
                child.metadata["source"] = filename
                child.metadata["source_type"] = source_type
                child.metadata["year"] = year
                child.metadata["page_number"] = pnum
                child.metadata["parent_id"] = parent_id
                child.metadata["child_index"] = child_idx
                child.metadata["parent_text"] = parent_text
                yield child
                emitted += 1
                if emitted >= MAX_CHILD_CHUNKS_PER_PDF:
                    return


def _iter_table_child_docs(pdf_path: str) -> Iterable:
    """
    Table-aware parent-child chunking:
    - parent: full row with header context
    - child: each cell, retaining row/column metadata
    """
    filename = os.path.basename(pdf_path)
    source_type = get_source_type(filename)
    year = _extract_year(filename)
    emitted = 0

    try:
        with pdfplumber.open(pdf_path) as pdf:
            for pnum, page in enumerate(pdf.pages, start=1):
                tables = page.extract_tables() or []
                for t_idx, table in enumerate(tables):
                    if not table or len(table) < 2:
                        continue
                    header = [str(c).strip() if c else f"col_{i}" for i, c in enumerate(table[0])]
                    table_parent_id = f"{filename}|p{pnum}|table{t_idx}|{uuid.uuid4().hex[:8]}"

                    for r_idx, row in enumerate(table[1:], start=1):
                        row_vals = [str(c).strip() if c is not None else "" for c in row]
                        pairs = [f"{header[i]}={row_vals[i] if i < len(row_vals) else ''}" for i in range(len(header))]
                        parent_text = f"TABLE_ROW_CONTEXT :: " + " | ".join(pairs)
                        row_parent_id = f"{table_parent_id}|r{r_idx}"

                        # Child docs: each cell with structural metadata.
                        for c_idx, col_name in enumerate(header):
                            cell_val = row_vals[c_idx] if c_idx < len(row_vals) else ""
                            if not cell_val:
                                continue
                            child_text = f"{col_name}: {cell_val}"
                            md = {
                                "source": filename,
                                "source_type": source_type,
                                "year": year,
                                "page_number": pnum,
                                "parent_id": row_parent_id,
                                "parent_text": parent_text,
                                "table_parent_id": table_parent_id,
                                "table_index": t_idx,
                                "row_index": r_idx,
                                "col_index": c_idx,
                                "column_name": col_name,
                                "chunk_type": "table_cell",
                            }
                            yield Document(page_content=child_text, metadata=md)
                            emitted += 1
                            if emitted >= MAX_CHILD_CHUNKS_PER_PDF:
                                return
    except Exception as e:
        logger.warning(f"Table extraction failed for {filename}: {e}")


def process_pdfs() -> None:
    pdfs = list_cpcb_pdfs()
    if not pdfs:
        logger.error("No PDFs found for RAG indexing.")
        return

    logger.info(f"Found {len(pdfs)} PDFs. Building parent-child chunk index...")
    docs = []
    for pdf in pdfs:
        filename = os.path.basename(pdf)
        try:
            chunk_count_before = len(docs)
            docs.extend(list(_iter_parent_child_docs(pdf)))
            docs.extend(list(_iter_table_child_docs(pdf)))
            logger.info(f"[OK] {filename}: +{len(docs) - chunk_count_before} child chunks")
        except Exception as e:
            logger.error(f"[FAIL] {filename}: {e}")

    if not docs:
        logger.error("No chunks produced; skipping vector DB build.")
        return

    embeddings = OllamaEmbeddings(model=EMBED_MODEL, base_url=OLLAMA_URL)

    if os.path.exists(CHROMA_TMP_PATH):
        shutil.rmtree(CHROMA_TMP_PATH)

    db = Chroma(persist_directory=CHROMA_TMP_PATH, embedding_function=embeddings)
    total = len(docs)
    for start in range(0, total, EMBED_BATCH_SIZE):
        batch = docs[start : start + EMBED_BATCH_SIZE]
        batch_no = start // EMBED_BATCH_SIZE + 1
        for attempt in range(1, EMBED_RETRIES + 1):
            try:
                db.add_documents(batch)
                logger.info(
                    f"Embedded batch {batch_no}/{(total + EMBED_BATCH_SIZE - 1) // EMBED_BATCH_SIZE} "
                    f"({min(start + len(batch), total)}/{total} chunks)"
                )
                break
            except Exception as e:
                if attempt >= EMBED_RETRIES:
                    logger.error(f"Embedding batch {batch_no} failed after {attempt} attempts: {e}")
                    raise
                wait_seconds = attempt * 5
                logger.warning(
                    f"Embedding batch {batch_no} failed on attempt {attempt}: {e}. "
                    f"Retrying in {wait_seconds}s..."
                )
                time.sleep(wait_seconds)

    if hasattr(db, "persist"):
        db.persist()

    # On Windows, Chroma/SQLite can keep file handles open briefly after writes.
    # Release the wrapper before moving the completed temporary index.
    del db
    gc.collect()
    time.sleep(1)

    if os.path.exists(CHROMA_PATH):
        shutil.rmtree(CHROMA_PATH)
        logger.info("Removed old Chroma DB.")
    try:
        shutil.move(CHROMA_TMP_PATH, CHROMA_PATH)
    except PermissionError as e:
        if os.path.exists(CHROMA_PATH):
            logger.warning(
                f"Chroma temp cleanup was blocked by a Windows file handle, "
                f"but final DB exists at {CHROMA_PATH}: {e}"
            )
        else:
            raise
    logger.info(f"Parent-child ChromaDB ready at {CHROMA_PATH} with {len(docs)} chunks.")


def query_rag(question: str, n_results: int = 4):
    embeddings = OllamaEmbeddings(model=EMBED_MODEL, base_url=OLLAMA_URL)
    db = Chroma(persist_directory=CHROMA_PATH, embedding_function=embeddings)
    return db.similarity_search(question, k=n_results)


if __name__ == "__main__":
    process_pdfs()
