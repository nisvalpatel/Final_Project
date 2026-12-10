"""Read a Java ZIP in memory, prepare methods, and search their behavior."""

import io
import zipfile
from pathlib import PurePosixPath

import numpy as np

from .gemini_client import BATCH_SIZE, valid_vector
from .java_parser import parse_source


def read_zip(data):
    if len(data) > 2_000_000:
        raise ValueError("Use a ZIP smaller than 2 MB for this demo.")
    methods, warnings = [], []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = archive.infolist()
            if len(files) > 100 or sum(f.file_size for f in files) > 5_000_000:
                raise ValueError("Use at most 100 files and 5 MB of uncompressed source.")
            seen = set()
            for file in sorted(files, key=lambda item: item.filename):
                path = PurePosixPath(file.filename)
                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or "\\" in file.filename
                    or ":" in file.filename
                ):
                    raise ValueError("ZIP contains an unsafe file path.")
                if (file.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError("ZIP contains a symbolic link.")
                if file.is_dir() or path.suffix != ".java" or "__MACOSX" in path.parts:
                    continue
                if path.as_posix() in seen:
                    raise ValueError("ZIP contains duplicate Java file paths.")
                seen.add(path.as_posix())
                try:
                    parsed = parse_source(archive.read(file).decode("utf-8"), path.as_posix())
                    methods.extend(parsed.methods)
                    warnings.extend(parsed.warnings)
                except UnicodeError:
                    warnings.append(f"{path}: skipped a non-UTF-8 file.")
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        raise ValueError("Upload a valid, unencrypted ZIP file.") from error
    if not methods:
        raise ValueError("No Java methods with bodies were found in this ZIP.")
    if len(methods) > 30:
        raise ValueError("This free-tier demo supports at most 30 methods per upload.")
    return methods, warnings


def cosine(left, right):
    a, b = np.asarray(valid_vector(left)), np.asarray(valid_vector(right))
    if a.shape != b.shape:
        raise ValueError("Embedding dimensions do not match.")
    a, b = a / np.max(np.abs(a)), b / np.max(np.abs(b))
    return float(np.clip(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)), -1, 1))


def prepare(methods, records, client):
    """Completed batches remain available if quota interrupts preparation."""
    for offset in range(0, len(methods), BATCH_SIZE):
        batch = methods[offset : offset + BATCH_SIZE]
        missing = [method for method in batch if method.method_id not in records]
        summaries = [client.summarize(method.source_code) for method in missing]
        vectors = client.embed([summary.text() for summary, _ in summaries])
        for method, (summary, fallback), vector in zip(missing, summaries, vectors, strict=True):
            records[method.method_id] = {
                **method.metadata(),
                "source": method.source_code,
                "summary": summary.purpose,
                "embedding": vector,
                "fallback": fallback,
            }


def search(records, query, client):
    if not query.strip():
        raise ValueError("Describe the function to search for.")
    if not records:
        raise ValueError("Prepare a codebase before searching.")
    vector = client.embed([query])[0]
    ranked = sorted(records.values(), key=lambda row: -cosine(vector, row["embedding"]))[:5]
    verdicts = client.verify(
        query, [{"method_id": row["method_id"], "source": row["source"]} for row in ranked]
    )
    return [
        {
            **{k: v for k, v in row.items() if k != "embedding"},
            "score": cosine(vector, row["embedding"]),
            "assessment": verdicts[row["method_id"]],
        }
        for row in ranked
        if verdicts[row["method_id"]]["verdict"] == "likely_match"
    ]
