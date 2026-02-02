/**
 * Talent Management System - Frontend JavaScript
 * Handles all UI interactions and API calls
 */

// ============ API BASE URL ============
const API_BASE = '';  // Same origin

// ============ STATE ============
let employees = [];
let skills = [];

// ============ INITIALIZATION ============
document.addEventListener('DOMContentLoaded', () => {
    // Load initial data
    loadStatus();
    loadEmployees();
    loadSkills();

    // Setup event listeners
    setupEmployeeForm();
    setupUploadForm();
    setupQuickSearch();
    setupEmployeeFilter();

    // Refresh status every 30 seconds
    setInterval(loadStatus, 30000);
});

// ============ API HELPERS ============
async function apiGet(endpoint) {
    try {
        const response = await fetch(`${API_BASE}${endpoint}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return await response.json();
    } catch (error) {
        console.error(`API GET ${endpoint} failed:`, error);
        return null;
    }
}

async function apiPost(endpoint, data) {
    try {
        const response = await fetch(`${API_BASE}${endpoint}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || `HTTP ${response.status}`);
        }
        return await response.json();
    } catch (error) {
        console.error(`API POST ${endpoint} failed:`, error);
        throw error;
    }
}

async function apiPostFile(endpoint, formData) {
    try {
        const response = await fetch(`${API_BASE}${endpoint}`, {
            method: 'POST',
            body: formData
        });
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || `HTTP ${response.status}`);
        }
        return await response.json();
    } catch (error) {
        console.error(`API POST FILE ${endpoint} failed:`, error);
        throw error;
    }
}

async function apiDelete(endpoint) {
    try {
        const response = await fetch(`${API_BASE}${endpoint}`, {
            method: 'DELETE'
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return await response.json();
    } catch (error) {
        console.error(`API DELETE ${endpoint} failed:`, error);
        throw error;
    }
}

// ============ LOAD STATUS ============
async function loadStatus() {
    const data = await apiGet('/api/status');
    if (!data) return;

    // Update Ollama status badge
    const badge = document.getElementById('ollama-status');
    if (badge) {
        if (data.ollama_available) {
            badge.textContent = 'AI: Online';
            badge.className = 'status-badge online';
        } else {
            badge.textContent = 'AI: Offline';
            badge.className = 'status-badge offline';
        }
    }

    // Update statistics
    updateStat('stat-employees', data.graph_store?.employees || 0);
    updateStat('stat-skills', data.graph_store?.skills || 0);
    updateStat('stat-documents', data.vector_store?.documents || 0);
    updateStat('stat-solutions', data.vector_store?.solutions || 0);
}

function updateStat(elementId, value) {
    const el = document.getElementById(elementId);
    if (el) {
        el.textContent = value;
    }
}

// ============ LOAD EMPLOYEES ============
async function loadEmployees() {
    const data = await apiGet('/api/employees');
    if (!data) return;

    employees = data.employees || [];
    renderEmployeeList(employees);
    updateEmployeeSelect();
}

function renderEmployeeList(employeeList) {
    const container = document.getElementById('employee-list');
    if (!container) return;

    if (employeeList.length === 0) {
        container.innerHTML = '<p class="empty-state">Nessun dipendente registrato</p>';
        return;
    }

    container.innerHTML = employeeList.map(emp => `
        <div class="employee-item" data-id="${emp.id}">
            <div class="employee-info">
                <span class="employee-name">${emp.name || 'N/A'}</span>
                <span class="employee-meta">
                    ${emp.job_title || ''} 
                    ${emp.location ? `📍 ${emp.location}` : ''}
                    ${emp.department ? `| ${emp.department}` : ''}
                </span>
            </div>
            <div class="employee-actions">
                <button class="btn btn-secondary" onclick="viewEmployee('${emp.id}')">👁️</button>
                <button class="btn btn-danger" onclick="deleteEmployee('${emp.id}')">🗑️</button>
            </div>
        </div>
    `).join('');
}

function updateEmployeeSelect() {
    const select = document.getElementById('upload-employee');
    if (!select) return;

    select.innerHTML = '<option value="">-- Seleziona dipendente --</option>';
    employees.forEach(emp => {
        const option = document.createElement('option');
        option.value = emp.id;
        option.textContent = emp.name || emp.id;
        select.appendChild(option);
    });
}

// ============ LOAD SKILLS ============
async function loadSkills() {
    const data = await apiGet('/api/skills');
    if (!data) return;

    skills = data.skills || [];
    renderSkillsMap(skills);
}

function renderSkillsMap(skillList) {
    const container = document.getElementById('skills-map');
    if (!container) return;

    if (skillList.length === 0) {
        container.innerHTML = '<p class="empty-state">Nessuna competenza registrata</p>';
        return;
    }

    container.innerHTML = skillList.map(skill => `
        <span class="skill-tag" onclick="searchBySkill('${skill.name}')" title="${skill.category || 'general'}">
            ${skill.name}
            <span class="count">${skill.category || '?'}</span>
        </span>
    `).join('');
}

// ============ EMPLOYEE FORM ============
function setupEmployeeForm() {
    const form = document.getElementById('employee-form');
    if (!form) return;

    form.addEventListener('submit', async (e) => {
        e.preventDefault();

        const data = {
            name: document.getElementById('emp-name').value.trim(),
            email: document.getElementById('emp-email').value.trim(),
            job_title: document.getElementById('emp-title').value.trim(),
            department: document.getElementById('emp-dept').value.trim(),
            location: document.getElementById('emp-location').value.trim(),
            country: document.getElementById('emp-country').value.trim()
        };

        try {
            const result = await apiPost('/api/employees', data);
            alert(`✅ Dipendente "${data.name}" creato con successo!`);
            form.reset();
            loadEmployees();
            loadStatus();
        } catch (error) {
            alert(`❌ Errore: ${error.message}`);
        }
    });
}

// ============ UPLOAD FORM ============
function setupUploadForm() {
    const form = document.getElementById('upload-form');
    if (!form) return;

    form.addEventListener('submit', async (e) => {
        e.preventDefault();

        const employeeId = document.getElementById('upload-employee').value;
        const fileInput = document.getElementById('upload-file');
        const file = fileInput.files[0];

        if (!employeeId || !file) {
            alert('Seleziona un dipendente e un file');
            return;
        }

        // Show loading state
        const btnText = form.querySelector('.btn-text');
        const btnLoading = form.querySelector('.btn-loading');
        const submitBtn = form.querySelector('button[type="submit"]');
        
        if (btnText) btnText.style.display = 'none';
        if (btnLoading) btnLoading.style.display = 'inline';
        submitBtn.disabled = true;

        const formData = new FormData();
        formData.append('file', file);

        try {
            const result = await apiPostFile(`/api/employees/${employeeId}/documents`, formData);
            
            // Show result
            showUploadResult(result);
            form.reset();
            loadEmployees();
            loadSkills();
            loadStatus();
        } catch (error) {
            showUploadResult({ error: error.message }, true);
        } finally {
            // Reset button state
            if (btnText) btnText.style.display = 'inline';
            if (btnLoading) btnLoading.style.display = 'none';
            submitBtn.disabled = false;
        }
    });
}

function showUploadResult(result, isError = false) {
    const container = document.getElementById('upload-result');
    if (!container) return;

    container.style.display = 'block';

    if (isError || result.error) {
        container.className = 'result-box error';
        container.innerHTML = `<h4>❌ Errore</h4><p>${result.error}</p>`;
        return;
    }

    const skillsList = result.skills_extracted?.length > 0
        ? `<li>Competenze estratte: <strong>${result.skills_extracted.join(', ')}</strong></li>`
        : '<li>Nessuna competenza estratta automaticamente</li>';

    const certsList = result.certifications_extracted?.length > 0
        ? `<li>Certificazioni: <strong>${result.certifications_extracted.join(', ')}</strong></li>`
        : '';

    container.className = 'result-box success';
    container.innerHTML = `
        <h4>✅ Documento elaborato con successo!</h4>
        <ul>
            <li>File: ${result.filename}</li>
            <li>Testo estratto: ${result.text_length} caratteri</li>
            <li>Chunks indicizzati: ${result.chunks_indexed}</li>
            ${skillsList}
            ${certsList}
        </ul>
    `;

    // Auto-hide after 10 seconds
    setTimeout(() => {
        container.style.display = 'none';
    }, 10000);
}

// ============ QUICK SEARCH ============
function setupQuickSearch() {
    const input = document.getElementById('quick-search');
    const btn = document.getElementById('quick-search-btn');
    
    if (!input || !btn) return;

    btn.addEventListener('click', () => performSearch(input.value));
    input.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') performSearch(input.value);
    });
}

async function performSearch(query) {
    if (!query.trim()) {
        alert('Inserisci una query di ricerca');
        return;
    }

    const container = document.getElementById('search-results');
    if (!container) return;

    container.style.display = 'block';
    container.innerHTML = '<div class="loading"><div class="spinner"></div></div>';

    const data = await apiGet(`/api/search/employees?q=${encodeURIComponent(query)}`);
    
    if (!data || !data.results) {
        container.innerHTML = '<p class="empty-state">Errore nella ricerca</p>';
        return;
    }

    if (data.results.length === 0) {
        container.innerHTML = '<p class="empty-state">Nessun risultato trovato</p>';
        return;
    }

    container.innerHTML = `
        <p class="hint">Query espansa: "${data.expanded_query}" - ${data.count} risultati</p>
        ${data.results.map(r => `
            <div class="result-item">
                <span class="similarity">${(r.similarity * 100).toFixed(0)}% match</span>
                <h4>${r.metadata?.name || r.id}</h4>
                <div class="meta">
                    ${r.metadata?.job_title || ''} 
                    ${r.metadata?.location ? `📍 ${r.metadata.location}` : ''}
                    ${r.metadata?.department ? `| ${r.metadata.department}` : ''}
                </div>
                <div class="skills">
                    ${(r.skills || []).map(s => `
                        <span class="skill-badge">${s.skill?.name || 'N/A'} (${s.proficiency || '?'})</span>
                    `).join('')}
                </div>
            </div>
        `).join('')}
    `;
}

function searchBySkill(skillName) {
    const input = document.getElementById('quick-search');
    if (input) {
        input.value = skillName;
        performSearch(skillName);
    }
}

// ============ EMPLOYEE FILTER ============
function setupEmployeeFilter() {
    const input = document.getElementById('employee-filter');
    if (!input) return;

    input.addEventListener('input', (e) => {
        const query = e.target.value.toLowerCase();
        const filtered = employees.filter(emp => 
            emp.name?.toLowerCase().includes(query) ||
            emp.job_title?.toLowerCase().includes(query) ||
            emp.location?.toLowerCase().includes(query)
        );
        renderEmployeeList(filtered);
    });
}

// ============ EMPLOYEE ACTIONS ============
async function viewEmployee(employeeId) {
    // Navigate to profile page
    window.location.href = `/employee/${employeeId}`;
}

async function deleteEmployee(employeeId) {
    const emp = employees.find(e => e.id === employeeId);
    const name = emp?.name || employeeId;

    if (!confirm(`Sei sicuro di voler eliminare "${name}"?`)) {
        return;
    }

    try {
        await apiDelete(`/api/employees/${employeeId}`);
        alert(`✅ Dipendente "${name}" eliminato`);
        loadEmployees();
        loadSkills();
        loadStatus();
    } catch (error) {
        alert(`❌ Errore: ${error.message}`);
    }
}

// ============ UTILITY FUNCTIONS ============
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// ============ EXPORT FOR GLOBAL ACCESS ============
window.viewEmployee = viewEmployee;
window.deleteEmployee = deleteEmployee;
window.searchBySkill = searchBySkill;