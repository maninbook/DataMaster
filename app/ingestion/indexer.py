"""벡터 스토어(Chroma) 인덱싱. 청크 메타데이터에 열람등급(min_rank_level)을 저장해
검색 시점에 권한 필터를 강제할 수 있게 한다."""
from functools import lru_cache

from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

from app.config import get_settings
from app.ingestion.chunker import Chunk

COLLECTION = "documents"


@lru_cache
def get_vectorstore() -> Chroma:
    settings = get_settings()
    settings.ensure_dirs()
    embeddings = OpenAIEmbeddings(
        model=settings.openai_embedding_model, api_key=settings.openai_api_key
    )
    return Chroma(
        collection_name=COLLECTION,
        embedding_function=embeddings,
        persist_directory=str(settings.chroma_dir),
    )


def index_chunks(document_id: str, filename: str, min_rank_level: int, chunks: list[Chunk]) -> int:
    if not chunks:
        return 0
    vs = get_vectorstore()
    vs.add_texts(
        texts=[c.text for c in chunks],
        metadatas=[
            {
                "document_id": document_id,
                "filename": filename,
                "page": c.page,
                "min_rank_level": min_rank_level,
            }
            for c in chunks
        ],
        ids=[f"{document_id}:{i}" for i in range(len(chunks))],
    )
    return len(chunks)


def delete_document_vectors(document_id: str) -> None:
    vs = get_vectorstore()
    vs.delete(where={"document_id": document_id})
