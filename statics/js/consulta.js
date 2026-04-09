// Funcionalidades de consulta IDMP

document.addEventListener('DOMContentLoaded', function() {
    // Autocompletado para sustancias
    const sustanciaInput = document.getElementById('sustancia');
    const sustanciaSuggestions = document.getElementById('sustancias-suggestions');
    
    if (sustanciaInput) {
        let timeoutId;
        
        sustanciaInput.addEventListener('input', function() {
            clearTimeout(timeoutId);
            const termino = this.value.trim();
            
            if (termino.length < 2) {
                sustanciaSuggestions.style.display = 'none';
                return;
            }
            
            timeoutId = setTimeout(() => {
                fetch(`/api/sustancias/?q=${encodeURIComponent(termino)}`)
                    .then(response => response.json())
                    .then(data => {
                        if (data.suggestions && data.suggestions.length > 0) {
                            sustanciaSuggestions.innerHTML = data.suggestions.map(s => `
                                <div class="autocomplete-suggestion" data-value="${s.sustancia}">
                                    <strong>${s.sustancia}</strong>
                                    ${s.unii ? `<span style="color: #7A7A7A; font-size: 11px; margin-left: 8px;">${s.unii}</span>` : ''}
                                </div>
                            `).join('');
                            
                            sustanciaSuggestions.style.display = 'block';
                            
                            // Event listeners para sugerencias
                            sustanciaSuggestions.querySelectorAll('.autocomplete-suggestion').forEach(el => {
                                el.addEventListener('click', function() {
                                    sustanciaInput.value = this.dataset.value;
                                    sustanciaSuggestions.style.display = 'none';
                                });
                            });
                        } else {
                            sustanciaSuggestions.style.display = 'none';
                        }
                    })
                    .catch(error => console.error('Error:', error));
            }, 300);
        });
        
        // Cerrar sugerencias al hacer click fuera
        document.addEventListener('click', function(e) {
            if (!sustanciaInput.contains(e.target) && !sustanciaSuggestions.contains(e.target)) {
                sustanciaSuggestions.style.display = 'none';
            }
        });
    }
    
    // Autocompletado para organizaciones
    const orgInput = document.getElementById('organizacion');
    const orgSuggestions = document.getElementById('organizaciones-suggestions');
    
    if (orgInput) {
        let timeoutId;
        
        orgInput.addEventListener('input', function() {
            clearTimeout(timeoutId);
            const termino = this.value.trim();
            
            if (termino.length < 2) {
                orgSuggestions.style.display = 'none';
                return;
            }
            
            timeoutId = setTimeout(() => {
                fetch(`/api/organizaciones/?q=${encodeURIComponent(termino)}`)
                    .then(response => response.json())
                    .then(data => {
                        if (data.suggestions && data.suggestions.length > 0) {
                            orgSuggestions.innerHTML = data.suggestions.map(o => `
                                <div class="autocomplete-suggestion" data-value="${o.organizacion}">
                                    <strong>${o.organizacion}</strong>
                                    <span style="color: #7A7A7A; font-size: 11px; margin-left: 8px;">${o.country_code}</span>
                                </div>
                            `).join('');
                            
                            orgSuggestions.style.display = 'block';
                            
                            orgSuggestions.querySelectorAll('.autocomplete-suggestion').forEach(el => {
                                el.addEventListener('click', function() {
                                    orgInput.value = this.dataset.value;
                                    orgSuggestions.style.display = 'none';
                                });
                            });
                        } else {
                            orgSuggestions.style.display = 'none';
                        }
                    })
                    .catch(error => console.error('Error:', error));
            }, 300);
        });
        
        document.addEventListener('click', function(e) {
            if (!orgInput.contains(e.target) && !orgSuggestions.contains(e.target)) {
                orgSuggestions.style.display = 'none';
            }
        });
    }
    
    // Búsqueda en tiempo real (opcional)
    const searchForm = document.getElementById('formBusqueda');
    if (searchForm) {
        searchForm.addEventListener('submit', function(e) {
            const btn = this.querySelector('button[type="submit"]');
            btn.disabled = true;
            btn.innerHTML = '<span class="glyphicon glyphicon-refresh glyphicon-refresh-animate"></span> Buscando...';
        });
    }
    
    // Tooltips para códigos técnicos
    document.querySelectorAll('[data-toggle="tooltip"]').forEach(el => {
        el.addEventListener('mouseenter', function() {
            // Implementación simple de tooltip
            const tooltip = document.createElement('div');
            tooltip.className = 'custom-tooltip';
            tooltip.textContent = this.dataset.toggle;
            // Posicionamiento y estilos...
        });
    });
});

// Función para copiar al portapapeles
function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        alert('Copiado al portapapeles: ' + text);
    });
}

// Función para exportar a JSON
function exportToJSON(data, filename) {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}