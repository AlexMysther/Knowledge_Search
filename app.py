"""
Main Application - Gateway and API.
This is the entry point for the Talent Management System.
Handles HTTP requests and routes them to appropriate services.
"""

import os
import uuid
from datetime import datetime
from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename

# Import our modules
from vector_store import get_vector_store
from graph_store import get_graph_store, NodeType, RelationType
from document_processor import DocumentProcessor
from ollama_service import get_ollama_service

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Configuration
app.config['UPLOAD_FOLDER'] = './data/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'pdf', 'docx', 'pptx', 'txt', 'md'}

# Ensure directories exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('./data', exist_ok=True)

# Initialize services
vector_store = get_vector_store()
graph_store = get_graph_store()
doc_processor = DocumentProcessor()
ollama = get_ollama_service()


def allowed_file(filename):
    """Check if file extension is allowed."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def generate_id(prefix=""):
    """Generate a unique ID."""
    return f"{prefix}{uuid.uuid4().hex[:12]}"


# ============ FRONTEND ROUTES ============

@app.route('/')
def index():
    """Main page."""
    return render_template('index.html')


@app.route('/search')
def search_page():
    """Search page."""
    return render_template('search.html')


@app.route('/employee/<employee_id>')
def employee_page(employee_id):
    """Employee profile page."""
    return render_template('profile.html', employee_id=employee_id)


@app.route('/documents')
def documents_page():
    """Documents analysis page."""
    return render_template('documents.html')


@app.route('/document/<doc_id>')
def document_detail_page(doc_id):
    """Single document detail page."""
    return render_template('document_detail.html', doc_id=doc_id)


# ============ API: SYSTEM STATUS ============

@app.route('/api/status', methods=['GET'])
def get_status():
    """Get system status and statistics."""
    vector_stats = vector_store.get_statistics()
    graph_stats = graph_store.get_statistics()
    ollama_available = ollama.is_available()
    
    return jsonify({
        "status": "online",
        "timestamp": datetime.now().isoformat(),
        "ollama_available": ollama_available,
        "ollama_models": ollama.list_models() if ollama_available else [],
        "vector_store": vector_stats,
        "graph_store": graph_stats
    })


# ============ API: EMPLOYEES ============

@app.route('/api/employees', methods=['GET'])
def list_employees():
    """List all employees."""
    employees = graph_store.get_nodes_by_type(NodeType.EMPLOYEE)
    return jsonify({"employees": employees})


@app.route('/api/employees', methods=['POST'])
def create_employee():
    """Create a new employee."""
    data = request.json
    
    if not data.get('name') or not data.get('email'):
        return jsonify({"error": "Name and email are required"}), 400
    
    employee_id = generate_id("emp_")
    
    # Add to graph store
    graph_store.add_employee(
        employee_id,
        data['name'],
        email=data.get('email'),
        job_title=data.get('job_title'),
        department=data.get('department'),
        location=data.get('location'),
        country=data.get('country')
    )
    
    # Create description for vector store
    description = f"{data['name']}. "
    if data.get('job_title'):
        description += f"Ruolo: {data['job_title']}. "
    if data.get('department'):
        description += f"Dipartimento: {data['department']}. "
    if data.get('location'):
        description += f"Sede: {data['location']}. "
    
    vector_store.add_employee(
        employee_id,
        data['name'],
        description,
        metadata={
            'email': data.get('email'),
            'job_title': data.get('job_title'),
            'department': data.get('department'),
            'location': data.get('location'),
            'country': data.get('country')
        }
    )
    
    return jsonify({
        "success": True,
        "employee_id": employee_id,
        "message": f"Employee {data['name']} created"
    }), 201


@app.route('/api/employees/<employee_id>', methods=['GET'])
def get_employee(employee_id):
    """Get employee details with skills."""
    employee = graph_store.get_node(employee_id)
    
    if not employee:
        return jsonify({"error": "Employee not found"}), 404
    
    skills = graph_store.get_employee_skills(employee_id)
    relations = graph_store.get_relations(employee_id)
    
    return jsonify({
        "employee": employee,
        "skills": skills,
        "relations": relations
    })


@app.route('/api/employees/<employee_id>', methods=['DELETE'])
def delete_employee(employee_id):
    """Delete an employee."""
    graph_store.delete_node(employee_id)
    vector_store.delete_employee(employee_id)
    
    return jsonify({"success": True, "message": "Employee deleted"})


# ============ API: SKILLS ============

@app.route('/api/skills', methods=['GET'])
def list_skills():
    """List all skills."""
    skills = graph_store.get_nodes_by_type(NodeType.SKILL)
    return jsonify({"skills": skills})


@app.route('/api/skills', methods=['POST'])
def create_skill():
    """Create a new skill."""
    data = request.json
    
    if not data.get('name'):
        return jsonify({"error": "Skill name is required"}), 400
    
    skill_id = generate_id("skill_")
    
    graph_store.add_skill(
        skill_id,
        data['name'],
        category=data.get('category'),
        description=data.get('description')
    )
    
    vector_store.add_skill(
        skill_id,
        data['name'],
        data.get('description', data['name']),
        category=data.get('category')
    )
    
    return jsonify({
        "success": True,
        "skill_id": skill_id,
        "message": f"Skill {data['name']} created"
    }), 201


@app.route('/api/employees/<employee_id>/skills', methods=['POST'])
def assign_skill(employee_id):
    """Assign a skill to an employee."""
    data = request.json
    
    if not data.get('skill_id'):
        return jsonify({"error": "skill_id is required"}), 400
    
    graph_store.assign_skill(
        employee_id,
        data['skill_id'],
        proficiency=data.get('proficiency', 'intermedio'),
        years=data.get('years_experience')
    )
    
    # Update employee description in vector store
    employee = graph_store.get_node(employee_id)
    skills = graph_store.get_employee_skills(employee_id)
    
    skill_names = [s['skill']['name'] for s in skills if s.get('skill')]
    description = f"{employee['name']}. Competenze: {', '.join(skill_names)}."
    
    vector_store.add_employee(
        employee_id,
        employee['name'],
        description,
        metadata=employee
    )
    
    return jsonify({"success": True, "message": "Skill assigned"})


# ============ API: DOCUMENT UPLOAD & PROCESSING ============

@app.route('/api/employees/<employee_id>/documents', methods=['POST'])
def upload_document(employee_id):
    """
    Upload and process a document for an employee.
    This is the key feature - automatic skill extraction!
    """
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    if not allowed_file(file.filename):
        return jsonify({"error": f"File type not allowed. Allowed: {ALLOWED_EXTENSIONS}"}), 400
    
    # Check employee exists
    employee = graph_store.get_node(employee_id)
    if not employee:
        return jsonify({"error": "Employee not found"}), 404
    
    # Save file
    filename = secure_filename(file.filename)
    doc_id = generate_id("doc_")
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{doc_id}_{filename}")
    file.save(file_path)
    
    # Extract text
    extraction_result = doc_processor.extract_text(file_path)
    
    if not extraction_result['success']:
        return jsonify({
            "error": f"Failed to extract text: {extraction_result['error']}"
        }), 500
    
    extracted_text = extraction_result['text']
    
    # Add document to vector store for search
    chunks_count = vector_store.add_document(
        doc_id,
        extracted_text,
        employee_id,
        filename
    )
    
    # Add document node to graph
    graph_store.add_document(doc_id, filename, employee_id=employee_id)
    graph_store.add_relation(employee_id, doc_id, RelationType.AUTHORED)
    
    # Use Ollama to extract skills (if available)
    skills_extracted = []
    certifications_extracted = []
    
    if ollama.is_available():
        ai_result = ollama.extract_skills(extracted_text)
        
        if ai_result['success'] and ai_result['data']:
            data = ai_result['data']
            
            # Process extracted skills
            for skill_data in data.get('skills', []):
                skill_name = skill_data.get('name')
                if skill_name:
                    # Create skill if doesn't exist
                    skill_id = generate_id("skill_")
                    graph_store.add_skill(
                        skill_id,
                        skill_name,
                        category=skill_data.get('category')
                    )
                    
                    # Assign to employee
                    level_map = {
                        'base': 'base',
                        'intermedio': 'intermedio',
                        'intermediate': 'intermedio',
                        'avanzato': 'avanzato',
                        'advanced': 'avanzato',
                        'esperto': 'esperto',
                        'expert': 'esperto'
                    }
                    proficiency = level_map.get(
                        skill_data.get('level', '').lower(), 
                        'intermedio'
                    )
                    
                    graph_store.assign_skill(employee_id, skill_id, proficiency=proficiency)
                    skills_extracted.append(skill_name)
            
            # Process certifications
            for cert_data in data.get('certifications', []):
                cert_name = cert_data.get('name')
                if cert_name:
                    certifications_extracted.append(cert_name)
            
            # Update employee description for better search
            if skills_extracted:
                current_skills = graph_store.get_employee_skills(employee_id)
                all_skill_names = [s['skill']['name'] for s in current_skills if s.get('skill')]
                
                description = f"{employee['name']}. "
                description += f"Competenze: {', '.join(all_skill_names)}. "
                if certifications_extracted:
                    description += f"Certificazioni: {', '.join(certifications_extracted)}."
                
                vector_store.add_employee(
                    employee_id,
                    employee['name'],
                    description,
                    metadata=employee
                )
    
    return jsonify({
        "success": True,
        "document_id": doc_id,
        "filename": filename,
        "text_length": len(extracted_text),
        "chunks_indexed": chunks_count,
        "skills_extracted": skills_extracted,
        "certifications_extracted": certifications_extracted,
        "message": "Document processed successfully"
    })


# ============ API: DOCUMENTS ============

@app.route('/api/documents', methods=['GET'])
def list_documents():
    """List all documents with extraction info."""
    documents = vector_store.get_all_documents()
    
    # Enrich with employee names from graph
    for doc in documents:
        if doc.get('employee_id'):
            employee = graph_store.get_node(doc['employee_id'])
            doc['employee_name'] = employee.get('name') if employee else 'Unknown'
    
    return jsonify({
        "documents": documents,
        "count": len(documents)
    })


@app.route('/api/documents/<doc_id>', methods=['GET'])
def get_document_detail(doc_id):
    """Get detailed info about a specific document."""
    document = vector_store.get_document(doc_id)
    
    if not document:
        return jsonify({"error": "Document not found"}), 404
    
    # Get employee info
    if document.get('employee_id'):
        employee = graph_store.get_node(document['employee_id'])
        document['employee'] = employee
        
        # Get skills that were extracted from this document
        skills = graph_store.get_employee_skills(document['employee_id'])
        document['extracted_skills'] = skills
    
    return jsonify(document)


# ============ API: SEARCH ============

@app.route('/api/search/employees', methods=['GET'])
def search_employees():
    """
    Semantic search for employees.
    Query: /api/search/employees?q=machine learning&location=Milano
    """
    query = request.args.get('q', '')
    location = request.args.get('location')
    department = request.args.get('department')
    limit = int(request.args.get('limit', 10))
    
    if not query:
        return jsonify({"error": "Query parameter 'q' is required"}), 400
    
    # Expand query with AI (if available)
    expanded_query = query
    if ollama.is_available():
        expansion = ollama.semantic_query_expansion(query)
        if expansion['success'] and expansion['data']:
            expanded_query = expansion['data'].get('search_query', query)
    
    # Build filter
    filter_metadata = {}
    if location:
        filter_metadata['location'] = location
    if department:
        filter_metadata['department'] = department
    
    # Search vector store
    results = vector_store.search_employees(
        expanded_query,
        n_results=limit,
        filter_metadata=filter_metadata if filter_metadata else None
    )
    
    # Enrich with graph data
    enriched_results = []
    for r in results:
        emp_id = r['id']
        skills = graph_store.get_employee_skills(emp_id)
        
        enriched_results.append({
            **r,
            'skills': skills
        })
    
    return jsonify({
        "query": query,
        "expanded_query": expanded_query,
        "results": enriched_results,
        "count": len(enriched_results)
    })


@app.route('/api/search/skills', methods=['GET'])
def search_skills():
    """Search for skills."""
    query = request.args.get('q', '')
    category = request.args.get('category')
    
    if not query:
        return jsonify({"error": "Query parameter 'q' is required"}), 400
    
    results = vector_store.search_skills(query, category=category)
    
    # Add employee count for each skill
    for r in results:
        employees = graph_store.get_employees_by_skill(r['id'])
        r['employee_count'] = len(employees)
        r['employees'] = employees[:5]  # First 5 employees
    
    return jsonify({
        "query": query,
        "results": results,
        "count": len(results)
    })


@app.route('/api/search/documents', methods=['GET'])
def search_documents():
    """Search through documents."""
    query = request.args.get('q', '')
    employee_id = request.args.get('employee_id')
    
    if not query:
        return jsonify({"error": "Query parameter 'q' is required"}), 400
    
    results = vector_store.search_documents(
        query,
        employee_id=employee_id
    )
    
    return jsonify({
        "query": query,
        "results": results,
        "count": len(results)
    })


# ============ API: SOLUTIONS ============

@app.route('/api/solutions', methods=['POST'])
def add_solution():
    """Add a problem-solution pair to the knowledge base."""
    data = request.json
    
    if not data.get('problem') or not data.get('solution'):
        return jsonify({"error": "Problem and solution are required"}), 400
    
    solution_id = generate_id("sol_")
    
    vector_store.add_solution(
        solution_id,
        data['problem'],
        data['solution'],
        metadata={
            'author': data.get('author'),
            'project': data.get('project'),
            'tags': data.get('tags', [])
        }
    )
    
    return jsonify({
        "success": True,
        "solution_id": solution_id,
        "message": "Solution added to knowledge base"
    }), 201


@app.route('/api/solutions/search', methods=['GET'])
def search_solutions():
    """Find solutions for a problem."""
    problem = request.args.get('problem', '')
    
    if not problem:
        return jsonify({"error": "Problem parameter is required"}), 400
    
    # Search past solutions
    past_solutions = vector_store.search_solutions(problem)
    
    # Get AI suggestion (if available)
    ai_suggestion = None
    if ollama.is_available():
        context = ""
        if past_solutions:
            context = "Soluzioni simili passate:\n"
            for sol in past_solutions[:3]:
                context += f"- {sol['content'][:200]}...\n"
        
        ai_result = ollama.find_solution(problem, context)
        if ai_result['success']:
            ai_suggestion = ai_result['data']
    
    return jsonify({
        "problem": problem,
        "past_solutions": past_solutions,
        "ai_suggestion": ai_suggestion
    })


# ============ API: ANALYTICS ============

@app.route('/api/analytics/skill-distribution', methods=['GET'])
def skill_distribution():
    """Get skill distribution across the organization."""
    distribution = graph_store.get_skill_distribution()
    return jsonify({"distribution": distribution})


@app.route('/api/analytics/location-skills', methods=['GET'])
def location_skills():
    """Get skills available at a location."""
    location = request.args.get('location')
    
    if not location:
        return jsonify({"error": "Location parameter is required"}), 400
    
    skills = graph_store.get_location_skills(location)
    return jsonify({
        "location": location,
        "skills": skills,
        "count": len(skills)
    })


@app.route('/api/analytics/skill-gaps/<project_id>', methods=['GET'])
def project_skill_gaps(project_id):
    """Find skill gaps for a project."""
    gaps = graph_store.find_skill_gaps(project_id)
    return jsonify({
        "project_id": project_id,
        "missing_skills": gaps
    })


# ============ API: CONNECTIONS ============

@app.route('/api/connections/path', methods=['GET'])
def find_connection_path():
    """Find path from employee to someone with a skill."""
    employee_id = request.args.get('employee_id')
    skill_id = request.args.get('skill_id')
    
    if not employee_id or not skill_id:
        return jsonify({"error": "employee_id and skill_id are required"}), 400
    
    path = graph_store.find_skill_path(employee_id, skill_id)
    return jsonify(path)


# ============ RUN APPLICATION ============

if __name__ == '__main__':
    print("=" * 50)
    print("Talent Management System")
    print("=" * 50)
    
    # Check Ollama
    if ollama.is_available():
        print("✓ Ollama is available")
        print(f"  Models: {ollama.list_models()}")
    else:
        print("✗ Ollama is not running")
        print("  Start with: ollama serve")
        print("  AI features will be disabled")
    
    # Show stats
    print(f"\nVector Store: {vector_store.get_statistics()}")
    print(f"Graph Store: {graph_store.get_statistics()}")
    
    print("\nStarting server on http://localhost:5000")
    print("=" * 50)
    
    app.run(debug=True, host='0.0.0.0', port=5000)
