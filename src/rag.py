# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from openai import OpenAI

from src.config import Settings
from src.departments import COMPANY_DEPARTMENTS_SET
from src.knowledge_base_sync import read_answers_from_csv

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    text: str
    source: str
    department: str
    distance: float


class OpenAIEmbeddingFunction(EmbeddingFunction[Documents]):
    def __init__(self, client: OpenAI, model: str) -> None:
        self.client = client
        self.model = model

    def __call__(self, input: Documents) -> Embeddings:
        text_input = list(input)
        if not text_input:
            return []

        response = self.client.embeddings.create(
            model=self.model,
            input=text_input,
        )
        return [item.embedding for item in response.data]


class KnowledgeBaseIndexer:
    def __init__(self, settings: Settings, openai_client: OpenAI) -> None:
        self.settings = settings
        self.kb_csv_path = Path(settings.knowledge_base_csv_path)
        self.client = chromadb.PersistentClient(path=settings.chroma_path)
        self.embedding_function = OpenAIEmbeddingFunction(
            client=openai_client,
            model=settings.openai_embedding_model,
        )
        self.collection = None

    def rebuild_index(self) -> None:
        self._delete_old_collection_if_exists()
        self.collection = self.client.create_collection(
            name=self.settings.chroma_collection,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"},
        )

        documents, metadatas, ids = self._load_and_chunk_documents()
        if not documents:
            return

        self.collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids,
        )

    def search(self, query: str, department: str, top_k: int) -> list[SearchResult]:
        if self.collection is None:
            self.collection = self.client.get_collection(
                name=self.settings.chroma_collection,
                embedding_function=self.embedding_function,
            )

        where_filter: dict[str, Any] | None = None
        if department in COMPANY_DEPARTMENTS_SET:
            where_filter = {"department": {"$in": [department, "general"]}}

        result = self.collection.query(
            query_texts=[query],
            n_results=top_k,
            where=where_filter,
        )

        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        output: list[SearchResult] = []
        for text, metadata, distance in zip(documents, metadatas, distances):
            output.append(
                SearchResult(
                    text=text,
                    source=str(metadata.get("source", "unknown")),
                    department=str(metadata.get("department", "unknown")),
                    distance=float(distance),
                )
            )
        return output

    def _delete_old_collection_if_exists(self) -> None:
        existing = self.client.list_collections()
        names = {item.name if hasattr(item, "name") else str(item) for item in existing}
        if self.settings.chroma_collection in names:
            self.client.delete_collection(name=self.settings.chroma_collection)

    def _load_and_chunk_documents(self) -> tuple[list[str], list[dict[str, str]], list[str]]:
        if not self.kb_csv_path.is_file():
            logger.warning(
                "Knowledge base file not found: %s (expected a CSV with an Answers column)",
                self.kb_csv_path.resolve(),
            )
            return [], [], []

        rows = read_answers_from_csv(self.kb_csv_path)
        if not rows:
            logger.warning(
                "No non-empty answers found in the Answers column of %s",
                self.kb_csv_path.resolve(),
            )

        all_documents: list[str] = []
        all_metadatas: list[dict[str, str]] = []
        all_ids: list[str] = []
        csv_label = self.kb_csv_path.name

        for row_num, raw_text in rows:
            chunks = self._chunk_text(raw_text, chunk_size=900, overlap=150)
            for index, chunk in enumerate(chunks):
                all_documents.append(chunk)
                all_metadatas.append(
                    {
                        "source": f"{csv_label}#L{row_num}",
                        "department": "general",
                        "chunk_index": str(index),
                    }
                )
                all_ids.append(str(uuid.uuid4()))

        return all_documents, all_metadatas, all_ids

    @staticmethod
    def _guess_department(file_path: Path) -> str:
        candidates = [
            file_path.stem,
            file_path.parent.name,
        ]
        for candidate in candidates:
            if candidate in COMPANY_DEPARTMENTS_SET:
                return candidate
        return "general"

    @staticmethod
    def _chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
        text = " ".join(text.split())
        if len(text) <= chunk_size:
            return [text]

        chunks: list[str] = []
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunks.append(text[start:end])
            if end == len(text):
                break
            start = end - overlap
        return chunks
