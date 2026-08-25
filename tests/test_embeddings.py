"""
Tests for embedding generation and cosine similarity.
"""
import pytest
import numpy as np
from app.embeddings import get_embedding, cosine_similarity


def test_get_embedding_returns_list():
    """Test that get_embedding returns a list."""
    text = "Hello world"
    embedding = get_embedding(text)

    assert isinstance(embedding, list)
    assert len(embedding) == 384  # all-MiniLM-L6-v2 produces 384 dimensions


def test_get_embedding_different_texts():
    """Test that different texts produce different embeddings."""
    text1 = "The quick brown fox jumps over the lazy dog"
    text2 = "Machine learning and artificial intelligence"

    emb1 = get_embedding(text1)
    emb2 = get_embedding(text2)

    assert emb1 != emb2


def test_get_embedding_same_text():
    """Test that same text produces same embedding (deterministic)."""
    text = "Testing semantic embeddings"

    emb1 = get_embedding(text)
    emb2 = get_embedding(text)

    # Should be identical (model is deterministic)
    assert np.allclose(emb1, emb2)


def test_cosine_similarity_identical():
    """Test that cosine similarity of identical vectors is 1.0."""
    vec = [1.0, 2.0, 3.0, 4.0]
    similarity = cosine_similarity(vec, vec)

    assert pytest.approx(similarity, abs=1e-6) == 1.0


def test_cosine_similarity_orthogonal():
    """Test that cosine similarity of orthogonal vectors is 0.0."""
    vec1 = [1.0, 0.0, 0.0]
    vec2 = [0.0, 1.0, 0.0]

    similarity = cosine_similarity(vec1, vec2)

    assert pytest.approx(similarity, abs=1e-6) == 0.0


def test_cosine_similarity_opposite():
    """Test that cosine similarity of opposite vectors is -1.0."""
    vec1 = [1.0, 0.0, 0.0]
    vec2 = [-1.0, 0.0, 0.0]

    similarity = cosine_similarity(vec1, vec2)

    assert pytest.approx(similarity, abs=1e-6) == -1.0


def test_cosine_similarity_range():
    """Test that cosine similarity is always in [-1, 1] range."""
    text1 = "Machine learning is amazing"
    text2 = "Deep neural networks are powerful"

    emb1 = get_embedding(text1)
    emb2 = get_embedding(text2)

    similarity = cosine_similarity(emb1, emb2)

    assert -1.0 <= similarity <= 1.0


def test_cosine_similarity_similar_texts():
    """Test that similar texts have high cosine similarity."""
    text1 = "The cat sat on the mat"
    text2 = "A cat was sitting on a mat"

    emb1 = get_embedding(text1)
    emb2 = get_embedding(text2)

    similarity = cosine_similarity(emb1, emb2)

    # Similar texts should have high similarity (> 0.7)
    assert similarity > 0.7


def test_cosine_similarity_dissimilar_texts():
    """Test that dissimilar texts have low cosine similarity."""
    text1 = "The weather is sunny today"
    text2 = "Quantum computing breakthrough announced"

    emb1 = get_embedding(text1)
    emb2 = get_embedding(text2)

    similarity = cosine_similarity(emb1, emb2)

    # Dissimilar texts should have lower similarity (< 0.5)
    assert similarity < 0.5
