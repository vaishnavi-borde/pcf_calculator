import chromadb
from chromadb.config import Settings
from langchain_google_genai import GoogleGenerativeAIEmbeddings
import os

# Ensure we have a persistent directory for Chroma
CHROMA_DIR = os.path.join(os.path.dirname(__file__), "chroma_db")
os.makedirs(CHROMA_DIR, exist_ok=True)

class VectorStore:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=CHROMA_DIR)
        
        # Using Gemini Embeddings for consistency
        # Note: In production, ensure GOOGLE_API_KEY is in environment
        try:
            self.embeddings = GoogleGenerativeAIEmbeddings(model="models/embedding-001")
        except Exception as e:
            # Fallback mock for testing if no API key
            self.embeddings = None

        self.collection = self.client.get_or_create_collection(
            name="pcf_knowledge",
            metadata={"hnsw:space": "cosine"}
        )

    def add_documents(self, documents: list[str], metadatas: list[dict], ids: list[str]):
        """Adds documents to the ChromaDB collection."""
        if not documents:
            return
            
        embeddings = [self.embeddings.embed_query(doc) for doc in documents] if self.embeddings else None
        
        if embeddings:
            self.collection.add(
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas,
                ids=ids
            )
        else:
            # Fallback if no embeddings model (e.g. testing)
            self.collection.add(
                documents=documents,
                metadatas=metadatas,
                ids=ids
            )

    def search(self, query: str, n_results: int = 5, where: dict = None):
        """Searches the vector database."""
        query_embedding = self.embeddings.embed_query(query) if self.embeddings else None
        
        if query_embedding:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
                where=where
            )
        else:
            # Fallback search (exact match mock behavior, Chroma requires embedding for real semantic search)
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results,
                where=where
            )
            
        return results

# Singleton instance
vector_store = VectorStore()
