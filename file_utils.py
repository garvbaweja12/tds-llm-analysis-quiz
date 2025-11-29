import os
import tempfile
from typing import Any, Dict, List, Tuple

import aiohttp
import pandas as pd


DOWNLOAD_DIR = os.path.join(tempfile.gettempdir(), "tds_llm_quiz_downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


async def download_file(url: str, timeout: int = 40) -> Tuple[str, str]:
    """
    Download a file to a temp directory and return (local_path, content_type).
    """
    filename = url.split("/")[-1].split("?")[0] or "downloaded_file"
    local_path = os.path.join(DOWNLOAD_DIR, filename)

    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=timeout) as resp:
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "")
            with open(local_path, "wb") as f:
                async for chunk in resp.content.iter_chunked(8192):
                    f.write(chunk)

    return local_path, content_type


def _summarize_table(path: str, max_rows: int = 5) -> str:
    """
    Summarize a CSV/TSV/Excel table using pandas.
    """
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in [".csv", ".txt"]:
            df = pd.read_csv(path)
        elif ext in [".tsv"]:
            df = pd.read_csv(path, sep="\t")
        elif ext in [".xlsx", ".xls"]:
            df = pd.read_excel(path)
        else:
            # Unknown table type; just return a generic note
            size = os.path.getsize(path)
            return f"File {os.path.basename(path)} (size={size} bytes, ext={ext})"
    except Exception as e:
        size = os.path.getsize(path)
        return f"File {os.path.basename(path)} (ext={ext}) could not be parsed by pandas: {e} (size={size} bytes)"

    head = df.head(max_rows)
    summary = f"Table file {os.path.basename(path)} with columns {list(df.columns)}. Preview:\n{head.to_markdown(index=False)}"
    return summary


def _summarize_json(path: str) -> str:
    import json

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            keys = list(data.keys())
            return f"JSON file {os.path.basename(path)} with top-level keys: {keys}"
        elif isinstance(data, list):
            return f"JSON file {os.path.basename(path)} with list of length {len(data)}"
        else:
            return f"JSON file {os.path.basename(path)} with type {type(data).__name__}"
    except Exception as e:
        size = os.path.getsize(path)
        return f"JSON file {os.path.basename(path)} could not be parsed: {e} (size={size} bytes)"


def build_files_summary(file_paths: List[str]) -> str:
    """
    Turn a list of local file paths into a text summary
    that can be passed to the LLM.
    """
    if not file_paths:
        return "No data files were linked on this page."

    parts: List[str] = []
    for path in file_paths:
        ext = os.path.splitext(path)[1].lower()
        if ext in [".csv", ".tsv", ".txt", ".xlsx", ".xls"]:
            parts.append(_summarize_table(path))
        elif ext == ".json":
            parts.append(_summarize_json(path))
        elif ext == ".pdf":
            size = os.path.getsize(path)
            parts.append(
                f"PDF file {os.path.basename(path)} (size={size} bytes). "
                "You currently only have this description, not the raw text."
            )
        else:
            size = os.path.getsize(path)
            parts.append(
                f"File {os.path.basename(path)} of type {ext} (size={size} bytes). "
                "No structured summary is available."
            )

    return "\n\n".join(parts)
