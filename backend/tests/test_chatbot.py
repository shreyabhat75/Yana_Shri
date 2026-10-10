"""Smoke test for chatbot: load PDF, chunk, and build an index (mocked embedder)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import os
import numpy as np
import pytest


@pytest.fixture(scope="module")
def chunks_for_primary_book():
    from backend.utils import PRIMARY_BOOK

    if not os.path.isfile(PRIMARY_BOOK):
        pytest.skip(f"{PRIMARY_BOOK} not present")
    from backend.chatbot import build_chunks_for_book, load_pdf_pages

    pages = load_pdf_pages(PRIMARY_BOOK)
    assert pages, "PDF has no extractable text"
    return build_chunks_for_book(PRIMARY_BOOK)


def test_chunk_pages_have_book_and_page(chunks_for_primary_book):
    for chunk in chunks_for_primary_book[:10]:
        assert "book" in chunk
        assert "page" in chunk
        assert "text" in chunk
        assert chunk["page"] >= 1


def test_build_index_with_dummy_model(chunks_for_primary_book):
    from backend.chatbot import build_index

    class DummyModel:
        dim = 8

        def encode(self, texts, **_):
            arr = np.zeros((len(texts), self.dim), dtype=np.float32)
            for i, text in enumerate(texts):
                arr[i, hash(text) % self.dim] = 1.0
            return arr

    index = build_index(chunks_for_primary_book, DummyModel())
    assert index.ntotal == len(chunks_for_primary_book)
