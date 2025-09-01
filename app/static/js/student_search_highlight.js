document.addEventListener('DOMContentLoaded', function() {
    const searchInput = document.getElementById('student-search-input');
    const studentLinks = document.querySelectorAll('.student-name-link');
    if (!searchInput) return;

    // Store original names
    studentLinks.forEach(link => {
        link.dataset.originalName = link.textContent;
    });

    function smartFilterNames() {
        const q = searchInput.value.trim();
        const regex = q ? new RegExp('(' + q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi') : null;
        studentLinks.forEach(link => {
            let name = link.dataset.originalName;
            const row = link.closest('tr');
            if (!q) {
                link.innerHTML = name;
                if (row) row.style.display = '';
                return;
            }
            if (name.toLowerCase().includes(q.toLowerCase())) {
                // Highlight
                link.innerHTML = name.replace(regex, '<span style="background: #ffe066; color: #222; border-radius: 3px; padding: 0 2px;">$1</span>');
                if (row) row.style.display = '';
            } else {
                // Hide row
                if (row) row.style.display = 'none';
            }
        });
    }

    searchInput.addEventListener('input', smartFilterNames);
    // Apply on page load if query exists
    if (searchInput.value.trim()) smartFilterNames();
});
