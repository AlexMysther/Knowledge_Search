"""
Vector Store module.
Handles ChromaDB for semantic search of skills, documents, and solutions.
This enables finding similar concepts even with different terminology.
"""

import chromadb
from chromadb.config import Settings
import os
import json
from datetime import datetime


class VectorStore:
    """
    Vector database for semantic search.
    
    Collections:
    - employees: Employee profiles and their descriptions
    - skills: Skills with descriptions and contexts
    - documents: Processed document chunks
    - solutions: Past solutions to problems
    """
    
    def __init__(self, persist_directory="./data/vectordb"):
        """Initialize ChromaDB with persistence."""
        self.persist_directory = persist_directory
        os.makedirs(persist_directory, exist_ok=True)
        
        # Initialize ChromaDB client with persistence
        self.client = chromadb.PersistentClient(path=persist_directory)
        
        # Initialize collections
        self._init_collections()
    
    def _init_collections(self):
        """Create or get all required collections."""
        
        # Collection for employee profiles
        self.employees = self.client.get_or_create_collection(
            name="employees",
            metadata={"description": "Employee profiles and expertise descriptions"}
        )
        
        # Collection for skills
        self.skills = self.client.get_or_create_collection(
            name="skills",
            metadata={"description": "Skills, competencies, and their contexts"}
        )
        
        # Collection for document chunks
        self.documents = self.client.get_or_create_collection(
            name="documents",
            metadata={"description": "Processed document content chunks"}
        )
        
        # Collection for solutions (knowledge base)
        self.solutions = self.client.get_or_create_collection(
            name="solutions",
            metadata={"description": "Past solutions and problem resolutions"}
        )
    
    # ============ EMPLOYEE OPERATIONS ============
    
    def add_employee(self, employee_id, name, description, metadata=None):
        """
        Add or update an employee profile.
        
        Args:
            employee_id: Unique identifier
            name: Employee name
            description: Text description of employee's expertise
            metadata: Additional info (location, department, etc.)
        """
        meta = metadata or {}
        meta['name'] = name
        meta['updated_at'] = datetime.now().isoformat()
        
        self.employees.upsert(
            ids=[str(employee_id)],
            documents=[description],
            metadatas=[meta]
        )
    
    def search_employees(self, query, n_results=10, filter_metadata=None):
        """
        Semantic search for employees.
        
        Args:
            query: Natural language query (e.g., "chi sa fare analisi spettrometrica?")
            n_results: Maximum results to return
            filter_metadata: Optional metadata filter (e.g., {"location": "Milano"})
        
        Returns:
            List of matching employees with similarity scores
        """
        results = self.employees.query(
            query_texts=[query],
            n_results=n_results,
            where=filter_metadata
        )
        
        return self._format_results(results)
    
    def get_employee(self, employee_id):
        """Get a specific employee by ID."""
        result = self.employees.get(ids=[str(employee_id)])
        if result['ids']:
            return {
                'id': result['ids'][0],
                'description': result['documents'][0] if result['documents'] else None,
                'metadata': result['metadatas'][0] if result['metadatas'] else {}
            }
        return None
    
    def get_all_employees(self):
        """Get all employees."""
        result = self.employees.get()
        employees = []
        for i, emp_id in enumerate(result['ids']):
            employees.append({
                'id': emp_id,
                'description': result['documents'][i] if result['documents'] else None,
                'metadata': result['metadatas'][i] if result['metadatas'] else {}
            })
        return employees
    
    def delete_employee(self, employee_id):
        """Delete an employee."""
        self.employees.delete(ids=[str(employee_id)])
    
    # ============ SKILL OPERATIONS ============
    
    def add_skill(self, skill_id, name, description, category=None, metadata=None):
        """
        Add or update a skill.
        
        Args:
            skill_id: Unique identifier
            name: Skill name
            description: Detailed description of the skill
            category: Skill category (e.g., "technical", "soft", "domain")
            metadata: Additional info
        """
        meta = metadata or {}
        meta['name'] = name
        meta['category'] = category
        meta['updated_at'] = datetime.now().isoformat()
        
        # Combine name and description for better semantic matching
        full_text = f"{name}: {description}"
        
        self.skills.upsert(
            ids=[str(skill_id)],
            documents=[full_text],
            metadatas=[meta]
        )
    
    def search_skills(self, query, n_results=10, category=None):
        """
        Semantic search for skills.
        
        Args:
            query: Natural language query
            n_results: Maximum results
            category: Filter by category
        
        Returns:
            List of matching skills
        """
        where_filter = {"category": category} if category else None
        
        results = self.skills.query(
            query_texts=[query],
            n_results=n_results,
            where=where_filter
        )
        
        return self._format_results(results)
    
    def get_all_skills(self):
        """Get all skills."""
        result = self.skills.get()
        skills = []
        for i, skill_id in enumerate(result['ids']):
            skills.append({
                'id': skill_id,
                'description': result['documents'][i] if result['documents'] else None,
                'metadata': result['metadatas'][i] if result['metadatas'] else {}
            })
        return skills
    
    # ============ DOCUMENT OPERATIONS ============
    
    def add_document_chunk(self, chunk_id, content, metadata=None):
        """
        Add a document chunk for search.
        
        Args:
            chunk_id: Unique identifier for the chunk
            content: Text content of the chunk
            metadata: Info about source (employee_id, filename, page, etc.)
        """
        meta = metadata or {}
        meta['indexed_at'] = datetime.now().isoformat()
        
        self.documents.upsert(
            ids=[str(chunk_id)],
            documents=[content],
            metadatas=[meta]
        )
    
    def add_document(self, doc_id, content, employee_id, filename, chunk_size=1000):
        """
        Add a full document, automatically chunking it.
        
        Args:
            doc_id: Document identifier
            content: Full text content
            employee_id: Owner of the document
            filename: Original filename
            chunk_size: Size of each chunk in characters
        """
        chunks = self._chunk_text(content, chunk_size)
        
        for i, chunk in enumerate(chunks):
            chunk_id = f"{doc_id}_chunk_{i}"
            metadata = {
                'document_id': str(doc_id),
                'employee_id': str(employee_id),
                'filename': filename,
                'chunk_index': i,
                'total_chunks': len(chunks)
            }
            self.add_document_chunk(chunk_id, chunk, metadata)
        
        return len(chunks)
    
    def search_documents(self, query, n_results=10, employee_id=None):
        """
        Search through documents.
        
        Args:
            query: Search query
            n_results: Maximum results
            employee_id: Filter by employee
        
        Returns:
            Matching document chunks
        """
        where_filter = {"employee_id": str(employee_id)} if employee_id else None
        
        results = self.documents.query(
            query_texts=[query],
            n_results=n_results,
            where=where_filter
        )
        
        return self._format_results(results)
    
    def get_all_documents(self):
        """
        Get all documents (grouped by document_id, not chunks).
        
        Returns:
            List of unique documents with metadata
        """
        result = self.documents.get()
        
        # Group chunks by document_id
        docs_map = {}
        
        for i, chunk_id in enumerate(result['ids']):
            metadata = result['metadatas'][i] if result['metadatas'] else {}
            doc_id = metadata.get('document_id', chunk_id)
            
            if doc_id not in docs_map:
                docs_map[doc_id] = {
                    'id': doc_id,
                    'filename': metadata.get('filename', 'Unknown'),
                    'employee_id': metadata.get('employee_id'),
                    'total_chunks': metadata.get('total_chunks', 1),
                    'indexed_at': metadata.get('indexed_at'),
                    'chunks': []
                }
            
            # Add chunk content
            if result['documents'] and i < len(result['documents']):
                docs_map[doc_id]['chunks'].append({
                    'chunk_index': metadata.get('chunk_index', 0),
                    'content': result['documents'][i]
                })
        
        # Sort chunks and combine full text
        documents = []
        for doc_id, doc in docs_map.items():
            doc['chunks'].sort(key=lambda x: x['chunk_index'])
            doc['full_text'] = '\n'.join([c['content'] for c in doc['chunks']])
            doc['text_preview'] = doc['full_text'][:500] + '...' if len(doc['full_text']) > 500 else doc['full_text']
            documents.append(doc)
        
        return documents
    
    def get_document(self, doc_id):
        """
        Get a specific document by ID with all its chunks.
        
        Args:
            doc_id: Document identifier
        
        Returns:
            Document with full text and metadata, or None
        """
        result = self.documents.get(
            where={"document_id": str(doc_id)}
        )
        
        if not result['ids']:
            return None
        
        chunks = []
        metadata = {}
        
        for i, chunk_id in enumerate(result['ids']):
            chunk_meta = result['metadatas'][i] if result['metadatas'] else {}
            
            if not metadata:
                metadata = {
                    'id': doc_id,
                    'filename': chunk_meta.get('filename', 'Unknown'),
                    'employee_id': chunk_meta.get('employee_id'),
                    'total_chunks': chunk_meta.get('total_chunks', 1),
                    'indexed_at': chunk_meta.get('indexed_at')
                }
            
            if result['documents'] and i < len(result['documents']):
                chunks.append({
                    'chunk_index': chunk_meta.get('chunk_index', 0),
                    'content': result['documents'][i]
                })
        
        chunks.sort(key=lambda x: x['chunk_index'])
        metadata['chunks'] = chunks
        metadata['full_text'] = '\n'.join([c['content'] for c in chunks])
        
        return metadata
    
    # ============ SOLUTION OPERATIONS ============
    
    def add_solution(self, solution_id, problem, solution, metadata=None):
        """
        Add a problem-solution pair to the knowledge base.
        
        Args:
            solution_id: Unique identifier
            problem: Description of the problem
            solution: How it was solved
            metadata: Additional context (who solved it, when, project, etc.)
        """
        meta = metadata or {}
        meta['problem_summary'] = problem[:200]  # Store short summary
        meta['created_at'] = datetime.now().isoformat()
        
        # Combine for semantic search
        full_text = f"Problem: {problem}\n\nSolution: {solution}"
        
        self.solutions.upsert(
            ids=[str(solution_id)],
            documents=[full_text],
            metadatas=[meta]
        )
    
    def search_solutions(self, problem_query, n_results=5):
        """
        Find similar past problems and their solutions.
        
        Args:
            problem_query: Description of the current problem
            n_results: Maximum solutions to return
        
        Returns:
            Similar past solutions
        """
        results = self.solutions.query(
            query_texts=[problem_query],
            n_results=n_results
        )
        
        return self._format_results(results)
    
    # ============ UTILITY METHODS ============
    
    def _chunk_text(self, text, chunk_size=1000, overlap=100):
        """Split text into overlapping chunks."""
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            
            # Try to break at sentence boundary
            if end < len(text):
                last_period = chunk.rfind('.')
                last_newline = chunk.rfind('\n')
                break_point = max(last_period, last_newline)
                
                if break_point > chunk_size // 2:
                    chunk = chunk[:break_point + 1]
                    end = start + break_point + 1
            
            chunks.append(chunk.strip())
            start = end - overlap
        
        return chunks
    
    def _format_results(self, results):
        """Format ChromaDB results into a cleaner structure."""
        formatted = []
        
        if not results['ids'] or not results['ids'][0]:
            return formatted
        
        for i, doc_id in enumerate(results['ids'][0]):
            item = {
                'id': doc_id,
                'content': results['documents'][0][i] if results['documents'] else None,
                'metadata': results['metadatas'][0][i] if results['metadatas'] else {},
                'distance': results['distances'][0][i] if results.get('distances') else None
            }
            # Convert distance to similarity score (0-1, higher is better)
            if item['distance'] is not None:
                item['similarity'] = 1 / (1 + item['distance'])
            formatted.append(item)
        
        return formatted
    
    def get_statistics(self):
        """Get counts for all collections."""
        return {
            'employees': self.employees.count(),
            'skills': self.skills.count(),
            'documents': self.documents.count(),
            'solutions': self.solutions.count()
        }
    
    def clear_all(self):
        """Clear all collections. Use with caution!"""
        for collection_name in ['employees', 'skills', 'documents', 'solutions']:
            self.client.delete_collection(collection_name)
        self._init_collections()


# Singleton instance
_vector_store = None

def get_vector_store():
    """Get or create the vector store singleton."""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store


# For testing
if __name__ == "__main__":
    store = VectorStore(persist_directory="./test_vectordb")
    
    # Test adding an employee
    store.add_employee(
        "emp_001",
        "Mario Rossi",
        "Esperto in spettrometria di massa, analisi chimica, Python per data analysis. "
        "10 anni di esperienza nel settore farmaceutico. Certificazione GMP.",
        {"location": "Milano", "department": "R&D", "country": "Italia"}
    )
    
    store.add_employee(
        "emp_002",
        "Laura Bianchi",
        "Specialista in machine learning, deep learning, computer vision. "
        "PhD in Intelligenza Artificiale. Esperienza con PyTorch e TensorFlow.",
        {"location": "Singapore", "department": "AI Lab", "country": "Singapore"}
    )
    
    # Test search
    print("Searching for 'analisi chimica':")
    results = store.search_employees("analisi chimica")
    for r in results:
        print(f"  - {r['metadata'].get('name')}: {r['similarity']:.2f}")
    
    print("\nSearching for 'machine learning':")
    results = store.search_employees("machine learning")
    for r in results:
        print(f"  - {r['metadata'].get('name')}: {r['similarity']:.2f}")
    
    print(f"\nStatistics: {store.get_statistics()}")
