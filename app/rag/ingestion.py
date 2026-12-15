from functools import lru_cache

from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from app.config import settings

@lru_cache(maxsize=1)
def get_embedding_model() -> HuggingFaceEmbeddings:
    """Load the embedding model on first use, so importing the app stays cheap."""
    return HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-mpnet-base-v2",
        model_kwargs={'device': 'cpu'},
        encode_kwargs={"normalize_embeddings": True},
    )

def prepare_documents(chunks):

    documents = []
    for chunk in chunks:
        documents.append(Document(
            page_content=chunk['chunk_text'],
            metadata={
                'page': chunk['page'],
                'document_name': chunk['document_name'],
                'chunk_id': chunk['chunk_id'],
                **({'document_id': chunk['document_id']} if 'document_id' in chunk else {}),
                **({'source_type': chunk['source_type']} if 'source_type' in chunk else {}),
                **({'chunk_index': chunk['chunk_index']} if 'chunk_index' in chunk else {})
            }
        ))
    return documents

def create_vector_store(documents):

    chunk_ids = [document.metadata['chunk_id'] for document in documents]
    vector_store = Chroma.from_documents(
        documents=documents,
        embedding = get_embedding_model(),
        collection_name=settings.chroma_collection_name,
        persist_directory=str(settings.chroma_persist_directory),
        ids=chunk_ids,
    )

    return vector_store

def load_vector_store():
    vector_store = Chroma(
        collection_name=settings.chroma_collection_name,
        embedding_function=get_embedding_model(),
        persist_directory=str(settings.chroma_persist_directory),
    )
    return vector_store

def load_pdf(file_path):

    reader = PdfReader(file_path)

    extracted_data = []
    for page_number, page in enumerate(reader.pages, start=1):
        extracted_data.append({
            "page": page_number,
            "content": page.extract_text() or ""
        })

    return extracted_data

def split_pages(pages, document_name):
    extracted_data = []
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    for page in pages:
        page_number = page["page"]
        chunks = text_splitter.split_text(page["content"])
        for chunk_number, chunk in enumerate(chunks, start=1):
            extracted_data.append({
                    "page": page_number,
                    "document_name": document_name,
                    "chunk_id": f"{document_name}_page_{page_number}_chunk_{chunk_number}",
                    "chunk_text": chunk,
                    "chunk_index": chunk_number,
                })
    return extracted_data









