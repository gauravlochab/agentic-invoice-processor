"""
ChromaDB client for semantic search over invoices, contracts, and audit logs.
"""
from typing import List, Dict, Any
import chromadb
from chromadb.config import Settings
import json

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class VectorStore:
    """
    ChromaDB-based vector store for semantic search.
    Collections: invoices, contracts, audit_logs
    """
    
    def __init__(self, persist_directory: str = "./data/chromadb"):
        """
        Initialize ChromaDB client.
        
        Args:
            persist_directory: Directory to persist vector data
        """
        self.client = chromadb.Client(Settings(
            persist_directory=persist_directory,
            anonymized_telemetry=False
        ))
        
        # Create collections
        self.invoices_collection = self.client.get_or_create_collection(
            name="invoices",
            metadata={"description": "Invoice embeddings for semantic search"}
        )
        
        self.contracts_collection = self.client.get_or_create_collection(
            name="contracts",
            metadata={"description": "Contract embeddings"}
        )
        
        self.audit_logs_collection = self.client.get_or_create_collection(
            name="audit_logs",
            metadata={"description": "Review decisions and audit trail"}
        )
        
        logger.info("chromadb_initialized", persist_dir=persist_directory)
    
    def add_invoice(self, invoice_id: str, invoice_data: Dict[str, Any]):
        """
        Add invoice to vector store.
        
        Args:
            invoice_id: UUID of invoice
            invoice_data: Invoice data dict
        """
        try:
            # Create searchable text
            text = f"""
            Vendor: {invoice_data.get('vendor_name')}
            Invoice Number: {invoice_data.get('invoice_number')}
            Total: {invoice_data.get('currency')} {invoice_data.get('total')}
            Date: {invoice_data.get('invoice_date')}
            Status: {invoice_data.get('status')}
            """
            
            self.invoices_collection.add(
                documents=[text],
                metadatas=[invoice_data],
                ids=[invoice_id]
            )
            
            logger.info("invoice_added_to_vector_store", invoice_id=invoice_id)
            
        except Exception as e:
            logger.error("add_invoice_failed", invoice_id=invoice_id, error=str(e))
    
    def search_invoices(self, query: str, n_results: int = 5) -> List[Dict[str, Any]]:
        """
        Search for similar invoices.
        
        Args:
            query: Search query
            n_results: Number of results to return
            
        Returns:
            List of matching invoices with metadata
        """
        try:
            results = self.invoices_collection.query(
                query_texts=[query],
                n_results=n_results
            )
            
            # Format results
            matches = []
            if results and results['ids']:
                for i, invoice_id in enumerate(results['ids'][0]):
                    matches.append({
                        "invoice_id": invoice_id,
                        "metadata": results['metadatas'][0][i] if results['metadatas'] else {},
                        "distance": results['distances'][0][i] if results.get('distances') else None
                    })
            
            logger.info("invoice_search_completed", query=query, results=len(matches))
            return matches
            
        except Exception as e:
            logger.error("search_invoices_failed", query=query, error=str(e))
            return []
    
    def add_audit_log(self, log_id: str, log_data: Dict[str, Any]):
        """
        Add audit log to vector store for decision search.
        
        Args:
            log_id: UUID of log entry
            log_data: Log data dict
        """
        try:
            text = f"""
            Invoice: {log_data.get('invoice_id')}
            Action: {log_data.get('action')}
            Stage: {log_data.get('stage')}
            Comment: {log_data.get('comment')}
            Reviewer: {log_data.get('reviewer_id')}
            """
            
            self.audit_logs_collection.add(
                documents=[text],
                metadatas=[log_data],
                ids=[log_id]
            )
            
            logger.info("audit_log_added_to_vector_store", log_id=log_id)
            
        except Exception as e:
            logger.error("add_audit_log_failed", log_id=log_id, error=str(e))
    
    def search_similar_decisions(self, query: str, n_results: int = 5) -> List[Dict[str, Any]]:
        """
        Search for similar past decisions.
        
        Args:
            query: Search query describing the scenario
            n_results: Number of results to return
            
        Returns:
            List of similar audit logs
        """
        try:
            results = self.audit_logs_collection.query(
                query_texts=[query],
                n_results=n_results
            )
            
            matches = []
            if results and results['ids']:
                for i, log_id in enumerate(results['ids'][0]):
                    matches.append({
                        "log_id": log_id,
                        "metadata": results['metadatas'][0][i] if results['metadatas'] else {},
                        "distance": results['distances'][0][i] if results.get('distances') else None
                    })
            
            logger.info("decision_search_completed", query=query, results=len(matches))
            return matches
            
        except Exception as e:
            logger.error("search_decisions_failed", query=query, error=str(e))
            return []


# Global vector store instance
_vector_store = None


def get_vector_store() -> VectorStore:
    """
    Get or create the global vector store instance.
    """
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store
