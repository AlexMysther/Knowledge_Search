"""
Ollama Service module.
Handles communication with the local Ollama LLM.
Used by all agents for AI-powered tasks.
"""

import requests
import json
from typing import Optional, Dict, Any, List


class OllamaService:
    """
    Service for interacting with Ollama API.
    Provides methods for text generation, skill extraction, and analysis.
    """
    
    def __init__(self, base_url="http://localhost:11434", model="llama3.2"):
        """
        Initialize Ollama service.
        
        Args:
            base_url: Ollama API endpoint
            model: Model to use (default: llama3.2)
        """
        self.base_url = base_url.rstrip('/')
        self.model = model
        self.timeout = 120  # seconds
    
    def is_available(self) -> bool:
        """Check if Ollama is running and accessible."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False
    
    def list_models(self) -> List[str]:
        """Get list of available models."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=10)
            if response.status_code == 200:
                data = response.json()
                return [m['name'] for m in data.get('models', [])]
            return []
        except requests.exceptions.RequestException:
            return []
    
    def generate(self, prompt: str, system_prompt: Optional[str] = None, 
                 temperature: float = 0.7, max_tokens: int = 2000) -> Dict[str, Any]:
        """
        Generate text using Ollama.
        
        Args:
            prompt: User prompt
            system_prompt: Optional system instructions
            temperature: Creativity (0.0 = deterministic, 1.0 = creative)
            max_tokens: Maximum response length
        
        Returns:
            Dict with 'success', 'response', 'error'
        """
        try:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens
                }
            }
            
            if system_prompt:
                payload["system"] = system_prompt
            
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                data = response.json()
                return {
                    "success": True,
                    "response": data.get("response", ""),
                    "error": None
                }
            else:
                return {
                    "success": False,
                    "response": None,
                    "error": f"API error: {response.status_code}"
                }
                
        except requests.exceptions.Timeout:
            return {
                "success": False,
                "response": None,
                "error": "Request timeout - model may be loading"
            }
        except requests.exceptions.RequestException as e:
            return {
                "success": False,
                "response": None,
                "error": f"Connection error: {str(e)}"
            }
    
    def chat(self, messages: List[Dict[str, str]], 
             temperature: float = 0.7) -> Dict[str, Any]:
        """
        Chat with context (multi-turn conversation).
        
        Args:
            messages: List of {"role": "user|assistant|system", "content": "..."}
            temperature: Creativity level
        
        Returns:
            Dict with 'success', 'response', 'error'
        """
        try:
            payload = {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": temperature
                }
            }
            
            response = requests.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                data = response.json()
                return {
                    "success": True,
                    "response": data.get("message", {}).get("content", ""),
                    "error": None
                }
            else:
                return {
                    "success": False,
                    "response": None,
                    "error": f"API error: {response.status_code}"
                }
                
        except requests.exceptions.RequestException as e:
            return {
                "success": False,
                "response": None,
                "error": f"Connection error: {str(e)}"
            }
    
    # ============ SPECIALIZED METHODS FOR TALENT SYSTEM ============
    
    def extract_skills(self, text: str) -> Dict[str, Any]:
        """
        Extract skills from document text (CV, certificate, etc.).
        
        Args:
            text: Document text content
        
        Returns:
            Dict with extracted skills, certifications, experience
        """
        system_prompt = """Sei un esperto HR che analizza documenti per estrarre competenze.
Analizza il testo e restituisci SOLO un JSON valido con questa struttura:
{
    "skills": [
        {"name": "nome competenza", "category": "technical|soft|domain|language", "level": "base|intermedio|avanzato|esperto"}
    ],
    "certifications": [
        {"name": "nome certificazione", "issuer": "ente certificatore", "year": 2023}
    ],
    "experience_years": numero,
    "languages": ["italiano", "inglese"],
    "education": [
        {"degree": "titolo", "field": "campo", "institution": "istituto"}
    ]
}
Rispondi SOLO con il JSON, senza altro testo."""

        prompt = f"""Analizza questo testo ed estrai tutte le competenze, certificazioni e informazioni professionali:

---
{text[:4000]}
---

Restituisci SOLO il JSON."""

        result = self.generate(prompt, system_prompt, temperature=0.3)
        
        if result["success"]:
            try:
                # Try to parse JSON from response
                response_text = result["response"].strip()
                
                # Handle markdown code blocks
                if response_text.startswith("```"):
                    lines = response_text.split("\n")
                    response_text = "\n".join(lines[1:-1])
                
                parsed = json.loads(response_text)
                return {
                    "success": True,
                    "data": parsed,
                    "error": None
                }
            except json.JSONDecodeError as e:
                return {
                    "success": False,
                    "data": None,
                    "error": f"JSON parsing error: {str(e)}",
                    "raw_response": result["response"]
                }
        
        return {
            "success": False,
            "data": None,
            "error": result["error"]
        }
    
    def analyze_skill_match(self, required_skills: List[str], 
                           candidate_skills: List[Dict]) -> Dict[str, Any]:
        """
        Analyze how well a candidate's skills match requirements.
        
        Args:
            required_skills: List of required skill names
            candidate_skills: List of candidate's skills with levels
        
        Returns:
            Match analysis with score and gaps
        """
        system_prompt = """Sei un esperto di HR e talent matching.
Analizza la corrispondenza tra competenze richieste e possedute.
Restituisci SOLO un JSON con questa struttura:
{
    "match_score": 0-100,
    "matched_skills": ["skill1", "skill2"],
    "missing_skills": ["skill3"],
    "partial_matches": [{"required": "X", "has": "Y", "relevance": 0-100}],
    "recommendation": "breve raccomandazione"
}"""

        prompt = f"""Competenze richieste: {json.dumps(required_skills)}

Competenze del candidato: {json.dumps(candidate_skills)}

Analizza la corrispondenza e restituisci il JSON."""

        result = self.generate(prompt, system_prompt, temperature=0.3)
        
        if result["success"]:
            try:
                response_text = result["response"].strip()
                if response_text.startswith("```"):
                    lines = response_text.split("\n")
                    response_text = "\n".join(lines[1:-1])
                
                parsed = json.loads(response_text)
                return {"success": True, "data": parsed, "error": None}
            except json.JSONDecodeError:
                return {
                    "success": False,
                    "data": None,
                    "error": "JSON parsing error",
                    "raw_response": result["response"]
                }
        
        return {"success": False, "data": None, "error": result["error"]}
    
    def find_solution(self, problem: str, context: str = "") -> Dict[str, Any]:
        """
        Analyze a problem and suggest solutions.
        
        Args:
            problem: Problem description
            context: Additional context (past solutions, constraints)
        
        Returns:
            Suggested solutions
        """
        system_prompt = """Sei un consulente esperto che aiuta a risolvere problemi aziendali.
Analizza il problema e suggerisci soluzioni concrete.
Restituisci un JSON con:
{
    "problem_summary": "sintesi del problema",
    "suggested_solutions": [
        {"solution": "descrizione", "pros": ["pro1"], "cons": ["contro1"], "effort": "low|medium|high"}
    ],
    "recommended_skills": ["competenze utili"],
    "similar_problems": ["problemi simili che potresti aver risolto"]
}"""

        prompt = f"""Problema: {problem}

Contesto aggiuntivo: {context if context else "Nessuno"}

Analizza e suggerisci soluzioni."""

        result = self.generate(prompt, system_prompt, temperature=0.5)
        
        if result["success"]:
            try:
                response_text = result["response"].strip()
                if response_text.startswith("```"):
                    lines = response_text.split("\n")
                    response_text = "\n".join(lines[1:-1])
                
                parsed = json.loads(response_text)
                return {"success": True, "data": parsed, "error": None}
            except json.JSONDecodeError:
                # Return raw response if JSON parsing fails
                return {
                    "success": True,
                    "data": {"raw_solution": result["response"]},
                    "error": None
                }
        
        return {"success": False, "data": None, "error": result["error"]}
    
    def generate_employee_description(self, skills: List[str], 
                                       experience: str, 
                                       certifications: List[str]) -> Dict[str, Any]:
        """
        Generate a semantic description of an employee for vector search.
        
        Args:
            skills: List of skills
            experience: Experience description
            certifications: List of certifications
        
        Returns:
            Rich text description for embedding
        """
        prompt = f"""Crea una descrizione professionale dettagliata (2-3 paragrafi) per un dipendente con:

Competenze: {', '.join(skills)}
Esperienza: {experience}
Certificazioni: {', '.join(certifications) if certifications else 'Nessuna'}

La descrizione deve includere sinonimi e termini correlati per facilitare la ricerca semantica.
Scrivi in italiano, in terza persona."""

        result = self.generate(prompt, temperature=0.6)
        
        return {
            "success": result["success"],
            "description": result["response"] if result["success"] else None,
            "error": result["error"]
        }
    
    def semantic_query_expansion(self, query: str) -> Dict[str, Any]:
        """
        Expand a search query with synonyms and related terms.
        
        Args:
            query: Original search query
        
        Returns:
            Expanded query terms
        """
        system_prompt = """Espandi la query di ricerca con sinonimi e termini correlati.
Restituisci un JSON:
{
    "original": "query originale",
    "expanded_terms": ["termine1", "termine2"],
    "related_skills": ["skill correlata"],
    "search_query": "query espansa per ricerca"
}"""

        prompt = f"Query da espandere: {query}"
        
        result = self.generate(prompt, system_prompt, temperature=0.4)
        
        if result["success"]:
            try:
                response_text = result["response"].strip()
                if response_text.startswith("```"):
                    lines = response_text.split("\n")
                    response_text = "\n".join(lines[1:-1])
                
                parsed = json.loads(response_text)
                return {"success": True, "data": parsed, "error": None}
            except json.JSONDecodeError:
                return {
                    "success": True,
                    "data": {"search_query": query},
                    "error": None
                }
        
        return {"success": False, "data": None, "error": result["error"]}


# Singleton instance
_ollama_service = None

def get_ollama_service(model="llama3.2"):
    """Get or create the Ollama service singleton."""
    global _ollama_service
    if _ollama_service is None:
        _ollama_service = OllamaService(model=model)
    return _ollama_service


# For testing
if __name__ == "__main__":
    service = OllamaService()
    
    print("Checking Ollama availability...")
    if service.is_available():
        print("✓ Ollama is running")
        print(f"Available models: {service.list_models()}")
        
        # Test skill extraction
        sample_cv = """
        Mario Rossi - Senior Research Scientist
        
        Esperienza: 10 anni nel settore farmaceutico
        
        Competenze tecniche:
        - Spettrometria di massa (GC-MS, LC-MS)
        - HPLC e tecniche cromatografiche
        - Python per analisi dati
        - Validazione metodi analitici (GMP)
        
        Certificazioni:
        - Certificazione GMP (2020)
        - Six Sigma Green Belt (2019)
        
        Lingue: Italiano (madrelingua), Inglese (C1), Tedesco (B1)
        
        Formazione:
        - PhD in Chimica Analitica, Università di Milano
        - Laurea Magistrale in Chimica, Università di Pavia
        """
        
        print("\nTesting skill extraction...")
        result = service.extract_skills(sample_cv)
        
        if result["success"]:
            print("Extracted data:")
            print(json.dumps(result["data"], indent=2, ensure_ascii=False))
        else:
            print(f"Error: {result['error']}")
            if result.get('raw_response'):
                print(f"Raw response: {result['raw_response'][:500]}")
    else:
        print("✗ Ollama is not running. Start it with: ollama serve")