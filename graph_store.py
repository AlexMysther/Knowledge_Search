"""
Graph Store module.
Handles relationships between employees, skills, projects, and documents.
Uses NetworkX for graph operations.

This enables:
- Finding who knows whom
- Discovering skill clusters
- Tracing knowledge paths (who can introduce me to an expert?)
- Identifying knowledge gaps
"""

import networkx as nx
import json
import os
from datetime import datetime
from enum import Enum


class NodeType(Enum):
    """Types of nodes in the graph."""
    EMPLOYEE = "employee"
    SKILL = "skill"
    PROJECT = "project"
    DOCUMENT = "document"
    DEPARTMENT = "department"
    LOCATION = "location"


class RelationType(Enum):
    """Types of relationships between nodes."""
    HAS_SKILL = "HAS_SKILL"           # Employee -> Skill
    WORKS_ON = "WORKS_ON"             # Employee -> Project
    REQUIRES = "REQUIRES"             # Project -> Skill
    AUTHORED = "AUTHORED"             # Employee -> Document
    KNOWS = "KNOWS"                   # Employee -> Employee (collaboration)
    BELONGS_TO = "BELONGS_TO"         # Employee -> Department
    LOCATED_IN = "LOCATED_IN"         # Employee -> Location
    RELATED_TO = "RELATED_TO"         # Skill -> Skill (similar skills)
    MENTORS = "MENTORS"               # Employee -> Employee (mentorship)


class GraphStore:
    """
    Graph database for relationship management.
    
    Nodes: Employees, Skills, Projects, Documents, Departments, Locations
    Edges: Various relationships with properties
    """
    
    def __init__(self, persist_path="./data/graph_store.json"):
        """Initialize the graph store."""
        self.persist_path = persist_path
        self.graph = nx.DiGraph()  # Directed graph
        
        # Load existing graph if available
        self._load()
    
    def _save(self):
        """Persist graph to JSON file."""
        os.makedirs(os.path.dirname(self.persist_path), exist_ok=True)
        
        # Convert graph to serializable format
        data = {
            'nodes': [],
            'edges': []
        }
        
        for node_id, attrs in self.graph.nodes(data=True):
            data['nodes'].append({
                'id': node_id,
                'attributes': attrs
            })
        
        for source, target, attrs in self.graph.edges(data=True):
            data['edges'].append({
                'source': source,
                'target': target,
                'attributes': attrs
            })
        
        with open(self.persist_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def _load(self):
        """Load graph from JSON file."""
        if os.path.exists(self.persist_path):
            try:
                with open(self.persist_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                self.graph.clear()
                
                for node in data.get('nodes', []):
                    self.graph.add_node(node['id'], **node['attributes'])
                
                for edge in data.get('edges', []):
                    self.graph.add_edge(
                        edge['source'], 
                        edge['target'], 
                        **edge['attributes']
                    )
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Warning: Could not load graph: {e}")
                self.graph = nx.DiGraph()
    
    # ============ NODE OPERATIONS ============
    
    def add_node(self, node_id, node_type, name, **attributes):
        """
        Add a node to the graph.
        
        Args:
            node_id: Unique identifier
            node_type: NodeType enum value
            name: Display name
            **attributes: Additional properties
        """
        self.graph.add_node(
            node_id,
            type=node_type.value if isinstance(node_type, NodeType) else node_type,
            name=name,
            created_at=datetime.now().isoformat(),
            **attributes
        )
        self._save()
    
    def add_employee(self, employee_id, name, **attributes):
        """Add an employee node."""
        self.add_node(employee_id, NodeType.EMPLOYEE, name, **attributes)
        
        # Auto-create location and department nodes if provided
        if 'location' in attributes:
            loc_id = f"loc_{attributes['location'].lower().replace(' ', '_')}"
            if not self.graph.has_node(loc_id):
                self.add_node(loc_id, NodeType.LOCATION, attributes['location'])
            self.add_relation(employee_id, loc_id, RelationType.LOCATED_IN)
        
        if 'department' in attributes:
            dept_id = f"dept_{attributes['department'].lower().replace(' ', '_')}"
            if not self.graph.has_node(dept_id):
                self.add_node(dept_id, NodeType.DEPARTMENT, attributes['department'])
            self.add_relation(employee_id, dept_id, RelationType.BELONGS_TO)
    
    def add_skill(self, skill_id, name, category=None, **attributes):
        """Add a skill node."""
        self.add_node(skill_id, NodeType.SKILL, name, category=category, **attributes)
    
    def add_project(self, project_id, name, **attributes):
        """Add a project node."""
        self.add_node(project_id, NodeType.PROJECT, name, **attributes)
    
    def add_document(self, doc_id, name, **attributes):
        """Add a document node."""
        self.add_node(doc_id, NodeType.DOCUMENT, name, **attributes)
    
    def get_node(self, node_id):
        """Get a node by ID."""
        if self.graph.has_node(node_id):
            return {'id': node_id, **self.graph.nodes[node_id]}
        return None
    
    def get_nodes_by_type(self, node_type):
        """Get all nodes of a specific type."""
        type_value = node_type.value if isinstance(node_type, NodeType) else node_type
        return [
            {'id': n, **attrs}
            for n, attrs in self.graph.nodes(data=True)
            if attrs.get('type') == type_value
        ]
    
    def delete_node(self, node_id):
        """Delete a node and all its relationships."""
        if self.graph.has_node(node_id):
            self.graph.remove_node(node_id)
            self._save()
    
    # ============ RELATIONSHIP OPERATIONS ============
    
    def add_relation(self, source_id, target_id, relation_type, **attributes):
        """
        Add a relationship between two nodes.
        
        Args:
            source_id: Source node ID
            target_id: Target node ID
            relation_type: RelationType enum value
            **attributes: Relationship properties (e.g., proficiency_level)
        """
        rel_type = relation_type.value if isinstance(relation_type, RelationType) else relation_type
        
        self.graph.add_edge(
            source_id,
            target_id,
            relation=rel_type,
            created_at=datetime.now().isoformat(),
            **attributes
        )
        self._save()
    
    def assign_skill(self, employee_id, skill_id, proficiency='intermedio', years=None):
        """Assign a skill to an employee."""
        self.add_relation(
            employee_id, 
            skill_id, 
            RelationType.HAS_SKILL,
            proficiency=proficiency,
            years_experience=years
        )
    
    def add_collaboration(self, employee1_id, employee2_id, project_id=None):
        """Record that two employees have worked together."""
        self.add_relation(
            employee1_id,
            employee2_id,
            RelationType.KNOWS,
            project=project_id
        )
        # Bidirectional
        self.add_relation(
            employee2_id,
            employee1_id,
            RelationType.KNOWS,
            project=project_id
        )
    
    def get_relations(self, node_id, relation_type=None, direction='outgoing'):
        """
        Get relationships for a node.
        
        Args:
            node_id: Node to query
            relation_type: Filter by relation type
            direction: 'outgoing', 'incoming', or 'both'
        """
        relations = []
        rel_filter = relation_type.value if isinstance(relation_type, RelationType) else relation_type
        
        if direction in ('outgoing', 'both'):
            for _, target, attrs in self.graph.out_edges(node_id, data=True):
                if rel_filter is None or attrs.get('relation') == rel_filter:
                    relations.append({
                        'source': node_id,
                        'target': target,
                        'target_node': self.get_node(target),
                        **attrs
                    })
        
        if direction in ('incoming', 'both'):
            for source, _, attrs in self.graph.in_edges(node_id, data=True):
                if rel_filter is None or attrs.get('relation') == rel_filter:
                    relations.append({
                        'source': source,
                        'source_node': self.get_node(source),
                        'target': node_id,
                        **attrs
                    })
        
        return relations
    
    # ============ QUERY OPERATIONS ============
    
    def get_employee_skills(self, employee_id):
        """Get all skills for an employee."""
        relations = self.get_relations(employee_id, RelationType.HAS_SKILL)
        return [
            {
                'skill': r['target_node'],
                'proficiency': r.get('proficiency'),
                'years': r.get('years_experience')
            }
            for r in relations if r.get('target_node')
        ]
    
    def get_employees_by_skill(self, skill_id):
        """Get all employees with a specific skill."""
        relations = self.get_relations(skill_id, RelationType.HAS_SKILL, direction='incoming')
        return [
            {
                'employee': r['source_node'],
                'proficiency': r.get('proficiency'),
                'years': r.get('years_experience')
            }
            for r in relations if r.get('source_node')
        ]
    
    def get_employees_by_location(self, location):
        """Get all employees in a location."""
        loc_id = f"loc_{location.lower().replace(' ', '_')}"
        relations = self.get_relations(loc_id, RelationType.LOCATED_IN, direction='incoming')
        return [r['source_node'] for r in relations if r.get('source_node')]
    
    def find_skill_path(self, employee_id, target_skill_id):
        """
        Find the shortest path from an employee to someone with a target skill.
        Useful for: "Who can introduce me to an expert in X?"
        
        Returns the chain of people connecting them.
        """
        # Find employees with the target skill
        experts = self.get_employees_by_skill(target_skill_id)
        expert_ids = [e['employee']['id'] for e in experts if e.get('employee')]
        
        if employee_id in expert_ids:
            return {'path': [employee_id], 'message': 'You already have this skill!'}
        
        # Find shortest path through KNOWS relationships
        shortest_path = None
        for expert_id in expert_ids:
            try:
                path = nx.shortest_path(
                    self.graph, 
                    employee_id, 
                    expert_id
                )
                if shortest_path is None or len(path) < len(shortest_path):
                    shortest_path = path
            except nx.NetworkXNoPath:
                continue
        
        if shortest_path:
            return {
                'path': shortest_path,
                'path_details': [self.get_node(n) for n in shortest_path],
                'hops': len(shortest_path) - 1
            }
        
        return {'path': None, 'message': 'No connection found'}
    
    def find_common_skills(self, employee1_id, employee2_id):
        """Find skills shared by two employees."""
        skills1 = set(s['skill']['id'] for s in self.get_employee_skills(employee1_id) if s.get('skill'))
        skills2 = set(s['skill']['id'] for s in self.get_employee_skills(employee2_id) if s.get('skill'))
        
        common = skills1.intersection(skills2)
        return [self.get_node(s) for s in common]
    
    def find_skill_gaps(self, project_id):
        """
        Find skills required by a project that no team member has.
        """
        # Get required skills
        required = self.get_relations(project_id, RelationType.REQUIRES)
        required_skills = set(r['target'] for r in required)
        
        # Get team members
        team = self.get_relations(project_id, RelationType.WORKS_ON, direction='incoming')
        team_ids = [r['source'] for r in team]
        
        # Get team skills
        team_skills = set()
        for emp_id in team_ids:
            for skill in self.get_employee_skills(emp_id):
                if skill.get('skill'):
                    team_skills.add(skill['skill']['id'])
        
        # Find gaps
        gaps = required_skills - team_skills
        return [self.get_node(s) for s in gaps]
    
    def get_related_skills(self, skill_id, depth=1):
        """Get skills related to a given skill."""
        related = set()
        to_explore = [skill_id]
        
        for _ in range(depth):
            next_explore = []
            for sid in to_explore:
                relations = self.get_relations(sid, RelationType.RELATED_TO, direction='both')
                for r in relations:
                    related_id = r['target'] if r['source'] == sid else r['source']
                    if related_id != skill_id and related_id not in related:
                        related.add(related_id)
                        next_explore.append(related_id)
            to_explore = next_explore
        
        return [self.get_node(s) for s in related]
    
    # ============ ANALYTICS ============
    
    def get_skill_distribution(self):
        """Get distribution of skills across the organization."""
        skills = self.get_nodes_by_type(NodeType.SKILL)
        distribution = []
        
        for skill in skills:
            employees = self.get_employees_by_skill(skill['id'])
            distribution.append({
                'skill': skill,
                'count': len(employees),
                'employees': employees
            })
        
        return sorted(distribution, key=lambda x: x['count'], reverse=True)
    
    def get_location_skills(self, location):
        """Get all skills available at a location."""
        employees = self.get_employees_by_location(location)
        skills = {}
        
        for emp in employees:
            if emp:
                for skill_rel in self.get_employee_skills(emp['id']):
                    skill = skill_rel.get('skill')
                    if skill:
                        sid = skill['id']
                        if sid not in skills:
                            skills[sid] = {
                                'skill': skill,
                                'experts': []
                            }
                        skills[sid]['experts'].append({
                            'employee': emp,
                            'proficiency': skill_rel.get('proficiency')
                        })
        
        return list(skills.values())
    
    def get_statistics(self):
        """Get graph statistics."""
        return {
            'total_nodes': self.graph.number_of_nodes(),
            'total_edges': self.graph.number_of_edges(),
            'employees': len(self.get_nodes_by_type(NodeType.EMPLOYEE)),
            'skills': len(self.get_nodes_by_type(NodeType.SKILL)),
            'projects': len(self.get_nodes_by_type(NodeType.PROJECT)),
            'locations': len(self.get_nodes_by_type(NodeType.LOCATION)),
            'departments': len(self.get_nodes_by_type(NodeType.DEPARTMENT))
        }
    
    def clear_all(self):
        """Clear the entire graph. Use with caution!"""
        self.graph.clear()
        self._save()


# Singleton instance
_graph_store = None

def get_graph_store():
    """Get or create the graph store singleton."""
    global _graph_store
    if _graph_store is None:
        _graph_store = GraphStore()
    return _graph_store


# For testing
if __name__ == "__main__":
    store = GraphStore(persist_path="./test_graph.json")
    store.clear_all()
    
    # Add employees
    store.add_employee("emp_001", "Mario Rossi", location="Milano", department="R&D")
    store.add_employee("emp_002", "Laura Bianchi", location="Singapore", department="AI Lab")
    store.add_employee("emp_003", "Giovanni Verdi", location="Milano", department="R&D")
    
    # Add skills
    store.add_skill("skill_001", "Spettrometria", category="technical")
    store.add_skill("skill_002", "Python", category="programming")
    store.add_skill("skill_003", "Machine Learning", category="AI")
    
    # Assign skills
    store.assign_skill("emp_001", "skill_001", proficiency="esperto", years=10)
    store.assign_skill("emp_001", "skill_002", proficiency="intermedio", years=3)
    store.assign_skill("emp_002", "skill_003", proficiency="esperto", years=5)
    store.assign_skill("emp_002", "skill_002", proficiency="avanzato", years=7)
    store.assign_skill("emp_003", "skill_002", proficiency="base", years=1)
    
    # Add collaboration
    store.add_collaboration("emp_001", "emp_003", project_id="proj_001")
    
    # Test queries
    print("Mario's skills:", store.get_employee_skills("emp_001"))
    print("\nPython experts:", store.get_employees_by_skill("skill_002"))
    print("\nMilano employees:", store.get_employees_by_location("Milano"))
    print("\nSkill distribution:", store.get_skill_distribution())
    print("\nStatistics:", store.get_statistics())