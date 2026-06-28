import os
from dotenv import load_dotenv
from llama_index.core import VectorStoreIndex, SimpleDirectoryReader, Settings
from llama_index.core.retrievers import VectorIndexRetriever
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.embeddings.google_genai import GoogleGenAIEmbedding
from llama_index.llms.google_genai import GoogleGenAI
from google.genai.types import EmbedContentConfig
from langchain.tools import tool

load_dotenv()

embed_model = GoogleGenAIEmbedding(
    model_name="gemini-embedding-001",
    api_key=os.getenv("GEMINI_API_KEY"),
    embed_batch_size=100,
    embedding_config=EmbedContentConfig(
        output_dimensionality=768,
        task_type="RETRIEVAL_DOCUMENT",
    ),
)

llm = GoogleGenAI(
    model="gemini-3.1-flash-lite",
    api_key=os.getenv("GEMINI_API_KEY"),
)

Settings.embed_model = embed_model
Settings.llm = llm

# Index built ONCE at import time -- not inside the tool function.
# If this were inside search_documents(), every single question would
# re-read and re-embed your entire document folder before answering.
# Index once at startup, query many times -- this is a real production
# pattern, not just a shortcut.
_documents = SimpleDirectoryReader("./data").load_data()
_index = VectorStoreIndex.from_documents(_documents, show_progress=True)
_retriever = VectorIndexRetriever(index=_index, similarity_top_k=3)
_query_engine = RetrieverQueryEngine(retriever=_retriever)


@tool
def search_documents(question: str) -> str:
    """Searches internal logistics policy documents covering shipping
    delays, cargo damage claims, and liability limits. Use this for
    questions about company policy, compensation rules, claims process,
    or liability caps -- NOT for live shipment tracking status."""
    response = _query_engine.query(question)
    print("Tool hit with response: ", response)
    return str(response)