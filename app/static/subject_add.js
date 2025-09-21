/**
 * Subject Add - Modern Interactive Interface
 * Enhanced with best practices and modern animations
 */

class SubjectAddManager {
    constructor() {
        this.selectedClassroomIds = [];
        this.allClassrooms = [];
        this.filteredClassrooms = [];
        this.init();
    }

    init() {
        this.setupInputAnimations();
        this.setupClassroomSelection();
        this.setupFormValidation();
        this.setupAccessibility();
        this.setupFiltering();
        this.initializeClassroomData();
    }

    /**
     * Setup input field animations and interactions
     */
    setupInputAnimations() {
        const nameInput = document.getElementById('name');
        if (!nameInput) return;

        // Enhanced focus effects
        nameInput.addEventListener('focus', (e) => {
            e.target.parentElement.classList.add('input-focused');
            this.animateInputFocus(e.target);
        });

        nameInput.addEventListener('blur', (e) => {
            e.target.parentElement.classList.remove('input-focused');
            this.animateInputBlur(e.target);
        });

        // Real-time validation
        nameInput.addEventListener('input', (e) => {
            this.validateSubjectName(e.target);
        });
    }

    /**
     * Setup classroom selection with enhanced animations
     */
    setupClassroomSelection() {
        const classroomCards = document.querySelectorAll('.classroom-card');
        const hiddenInput = document.getElementById('classrooms');
        const selectedClassesDiv = document.getElementById('selected-classes');

        if (!classroomCards.length || !hiddenInput || !selectedClassesDiv) return;

        classroomCards.forEach(card => {
            // Click handler
            card.addEventListener('click', () => {
                this.toggleClassroomSelection(card);
                this.updateSelectedDisplay(classroomCards, selectedClassesDiv, hiddenInput);
            });

            // Keyboard accessibility
            card.addEventListener('keydown', (e) => {
                if (e.key === ' ' || e.key === 'Enter') {
                    e.preventDefault();
                    this.toggleClassroomSelection(card);
                    this.updateSelectedDisplay(classroomCards, selectedClassesDiv, hiddenInput);
                }
            });

            // Enhanced hover effects
            card.addEventListener('mouseenter', () => {
                this.animateCardHover(card, true);
            });

            card.addEventListener('mouseleave', () => {
                this.animateCardHover(card, false);
            });
        });

        // Initial update
        this.updateSelectedDisplay(classroomCards, selectedClassesDiv, hiddenInput);
    }

    /**
     * Toggle classroom selection with animation
     */
    toggleClassroomSelection(card) {
        const id = card.getAttribute('data-id');
        const checkmark = card.querySelector('.checkmark');
        
        if (card.classList.contains('selected')) {
            // Deselect
            card.classList.remove('selected');
            checkmark.classList.add('hidden');
            checkmark.classList.remove('flex');
            this.selectedClassroomIds = this.selectedClassroomIds.filter(x => x !== id);
            this.animateDeselection(card);
        } else {
            // Select
            card.classList.add('selected');
            checkmark.classList.remove('hidden');
            checkmark.classList.add('flex');
            this.selectedClassroomIds.push(id);
            this.animateSelection(card);
        }
    }

    /**
     * Update selected classrooms display
     */
    updateSelectedDisplay(classroomCards, selectedClassesDiv, hiddenInput) {
        hiddenInput.value = this.selectedClassroomIds.join(',');
        
        if (this.selectedClassroomIds.length === 0) {
            selectedClassesDiv.innerHTML = `
                <span class="text-gray-500">لم يتم اختيار فصول بعد</span>
            `;
        } else {
            const selectedLabels = Array.from(classroomCards)
                .filter(card => card.classList.contains('selected'))
                .map(card => {
                    const name = card.querySelector('h3').textContent;
                    const grade = card.querySelector('p').textContent;
                    return `${name} ${grade}`;
                });
            
            selectedClassesDiv.innerHTML = `
                <div class="flex items-center justify-between">
                    <div>
                        <span class="text-primary font-semibold">الفصول المختارة (${this.selectedClassroomIds.length}):</span>
                        <span class="text-gray-700">${selectedLabels.join('، ')}</span>
                    </div>
                    <div class="bg-primary text-white px-2 py-1 rounded-full text-xs font-bold">
                        ${this.selectedClassroomIds.length}
                    </div>
                </div>
            `;
        }
    }

    /**
     * Setup form validation
     */
    setupFormValidation() {
        const form = document.querySelector('form');
        if (!form) return;

        form.addEventListener('submit', (e) => {
            if (!this.validateForm()) {
                e.preventDefault();
                this.showValidationErrors();
                return false;
            }
            // If validation passes, show loading animation
            const submitBtn = document.querySelector('button[type="submit"]');
            if (submitBtn) {
                this.animateSubmitButton(submitBtn);
            }
            return true;
        });
    }

    /**
     * Validate form data
     */
    validateForm() {
        const nameInput = document.getElementById('name');
        const teacherCheckboxes = document.querySelectorAll('input[name="teacher_ids"]:checked');
        
        let isValid = true;
        
        // Validate subject name
        if (!nameInput.value.trim()) {
            this.showFieldError(nameInput, 'يرجى إدخال اسم المادة');
            isValid = false;
        }
        
        // Validate teacher selection
        if (teacherCheckboxes.length === 0) {
            this.showTeacherError('يجب اختيار مدرس واحد على الأقل');
            isValid = false;
        }
        
        // Validate classroom selection
        if (this.selectedClassroomIds.length === 0) {
            this.showClassroomError('يجب اختيار فصل واحد على الأقل');
            isValid = false;
        }
        
        return isValid;
    }


    /**
     * Setup accessibility features
     */
    setupAccessibility() {
        // Add ARIA labels and descriptions
        const classroomCards = document.querySelectorAll('.classroom-card');
        classroomCards.forEach((card, index) => {
            card.setAttribute('aria-label', `اختيار فصل ${card.querySelector('h3').textContent}`);
            card.setAttribute('role', 'checkbox');
            card.setAttribute('aria-checked', 'false');
        });
    }

    /**
     * Initialize classroom data for filtering
     */
    initializeClassroomData() {
        const classroomCards = document.querySelectorAll('.classroom-card');
        this.allClassrooms = Array.from(classroomCards).map(card => ({
            element: card,
            id: card.getAttribute('data-id'),
            name: card.getAttribute('data-name'),
            grade: card.getAttribute('data-grade'),
            section: card.getAttribute('data-section')
        }));
        this.filteredClassrooms = [...this.allClassrooms];
        this.updateFilterResults();
    }

    /**
     * Setup filtering functionality
     */
    setupFiltering() {
        const typeFilter = document.getElementById('type-filter');
        const gradeFilter = document.getElementById('grade-filter');
        const branchFilter = document.getElementById('branch-filter');
        const searchFilter = document.getElementById('search-filter');
        const clearFiltersBtn = document.getElementById('clear-filters');
        const selectAllVisibleBtn = document.getElementById('select-all-visible');
        const deselectAllBtn = document.getElementById('deselect-all');

        if (!typeFilter || !gradeFilter || !branchFilter || !searchFilter) return;

        // Filter event listeners with debounce for search
        typeFilter.addEventListener('change', () => this.applyFiltersAjax());
        gradeFilter.addEventListener('change', () => this.applyFiltersAjax());
        branchFilter.addEventListener('change', () => this.applyFiltersAjax());
        
        let searchTimeout;
        searchFilter.addEventListener('input', () => {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => this.applyFiltersAjax(), 300);
        });

        // Action buttons
        if (clearFiltersBtn) {
            clearFiltersBtn.addEventListener('click', () => this.clearFilters());
        }

        if (selectAllVisibleBtn) {
            selectAllVisibleBtn.addEventListener('click', () => this.selectAllVisible());
        }

        if (deselectAllBtn) {
            deselectAllBtn.addEventListener('click', () => this.deselectAll());
        }
    }

    /**
     * Apply filters using AJAX for real-time database filtering
     */
    async applyFiltersAjax() {
        const typeFilter = document.getElementById('type-filter').value;
        const gradeFilter = document.getElementById('grade-filter').value;
        const branchFilter = document.getElementById('branch-filter').value;
        const searchFilter = document.getElementById('search-filter').value;
        
        // Show loading spinner
        this.showLoadingSpinner(true);
        
        try {
            const response = await fetch('/admin/subjects/filter-classrooms', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({
                    type: typeFilter,
                    grade: gradeFilter,
                    branch_id: branchFilter,
                    search: searchFilter
                })
            });
            
            if (!response.ok) {
                throw new Error('Network response was not ok');
            }
            
            const data = await response.json();
            this.updateClassroomCards(data.classrooms);
            this.updateFilterResults(data.total, data.classrooms.length);
            
        } catch (error) {
            console.error('Error filtering classrooms:', error);
            this.showError('حدث خطأ أثناء فلترة الفصول. يرجى المحاولة مرة أخرى.');
        } finally {
            this.showLoadingSpinner(false);
        }
    }

    /**
     * Update classroom cards with new data from server
     */
    updateClassroomCards(classrooms) {
        const container = document.getElementById('classroom-icons');
        const loadingSpinner = document.getElementById('loading-spinner');
        
        // Clear existing cards and empty messages (except loading spinner)
        const existingCards = container.querySelectorAll('.classroom-card');
        const existingMessages = container.querySelectorAll('.col-span-full:not(#loading-spinner)');
        existingCards.forEach(card => card.remove());
        existingMessages.forEach(msg => msg.remove());
        
        // Add new cards or show empty message
        if (classrooms.length === 0) {
            const emptyMessage = document.createElement('div');
            emptyMessage.className = 'col-span-full text-center py-12';
            emptyMessage.innerHTML = `
                <div class="text-gray-400 mb-4">
                    <svg class="w-16 h-16 mx-auto mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"></path>
                    </svg>
                </div>
                <h3 class="text-lg font-semibold text-gray-600 mb-2">لا توجد فصول مطابقة</h3>
                <p class="text-gray-500">جرب تعديل معايير البحث أو مسح الفلاتر</p>
            `;
            container.appendChild(emptyMessage);
        } else {
            classrooms.forEach((classroom, index) => {
                const cardElement = this.createClassroomCard(classroom);
                container.appendChild(cardElement);
                
                // Staggered animation
                setTimeout(() => {
                    cardElement.classList.add('filter-fade-in');
                }, index * 50);
            });
        }
        
        // Re-initialize classroom selection for new cards
        this.setupClassroomSelection();
        
        // Update internal data
        this.allClassrooms = Array.from(container.querySelectorAll('.classroom-card')).map(card => ({
            element: card,
            id: card.getAttribute('data-id'),
            name: card.getAttribute('data-name'),
            grade: card.getAttribute('data-grade'),
            type: card.getAttribute('data-type'),
            branch: card.getAttribute('data-branch')
        }));
    }

    /**
     * Update filter results counter
     */
    updateFilterResults(total, visible) {
        const resultsDiv = document.getElementById('filter-results');
        if (!resultsDiv) return;

        if (visible === total) {
            resultsDiv.innerHTML = `
                <span class="text-green-600 font-medium">عرض جميع الفصول (${total})</span>
            `;
        } else {
            resultsDiv.innerHTML = `
                <span class="text-blue-600 font-medium">عرض ${visible} من ${total} فصل</span>
            `;
        }
    }

    /**
     * Clear all filters
     */
    clearFilters() {
        document.getElementById('type-filter').value = '';
        document.getElementById('grade-filter').value = '';
        document.getElementById('branch-filter').value = '';
        document.getElementById('search-filter').value = '';
        this.applyFiltersAjax();
    }

    /**
     * Select all visible classrooms
     */
    selectAllVisible() {
        const visibleCards = document.querySelectorAll('.classroom-card:not([style*="display: none"])');
        visibleCards.forEach(card => {
            if (!card.classList.contains('selected')) {
                this.toggleClassroomSelection(card);
            }
        });
        this.updateSelectedDisplay(
            document.querySelectorAll('.classroom-card'),
            document.getElementById('selected-classes'),
            document.getElementById('classrooms')
        );
    }

    /**
     * Deselect all classrooms
     */
    deselectAll() {
        const classroomCards = document.querySelectorAll('.classroom-card');
        classroomCards.forEach(card => {
            if (card.classList.contains('selected')) {
                this.toggleClassroomSelection(card);
            }
        });
        this.updateSelectedDisplay(
            classroomCards,
            document.getElementById('selected-classes'),
            document.getElementById('classrooms')
        );
    }

    /**
     * Create classroom card element
     */
    createClassroomCard(classroom) {
        const cardDiv = document.createElement('div');
        cardDiv.className = 'classroom-card bg-white border-2 border-gray-200 rounded-xl p-4 cursor-pointer hover:border-primary/50 hover:shadow-md transition-all duration-300 relative group';
        cardDiv.setAttribute('data-id', classroom.id);
        cardDiv.setAttribute('data-name', classroom.name);
        cardDiv.setAttribute('data-grade', classroom.grade);
        cardDiv.setAttribute('data-type', classroom.type);
        cardDiv.setAttribute('data-branch', classroom.branch_name);
        cardDiv.setAttribute('tabindex', '0');
        cardDiv.setAttribute('title', `${classroom.name} (${classroom.grade}) - ${classroom.type}`);
        
        cardDiv.innerHTML = `
            <!-- Checkmark -->
            <div class="checkmark absolute top-2 left-2 w-7 h-7 bg-gradient-to-r from-success to-green-400 rounded-full hidden items-center justify-center shadow-lg border-2 border-white">
                <svg class="w-4 h-4 text-white font-bold" fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="3">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7"></path>
                </svg>
            </div>
            <!-- Content -->
            <div class="text-center">
                <div class="text-2xl mb-2">🏦</div>
                <h3 class="font-semibold text-gray-800 text-sm">${classroom.name}</h3>
                <p class="text-xs text-gray-500">(${classroom.grade})</p>
                <p class="text-xs text-blue-600 mt-1">${classroom.type}</p>
                ${classroom.branch_name !== 'غير محدد' ? `<p class="text-xs text-purple-600">${classroom.branch_name}</p>` : ''}
            </div>
        `;
        
        return cardDiv;
    }

    /**
     * Show/hide loading spinner
     */
    showLoadingSpinner(show) {
        const spinner = document.getElementById('loading-spinner');
        if (spinner) {
            spinner.style.display = show ? 'block' : 'none';
        }
    }

    /**
     * Show error message
     */
    showError(message) {
        const resultsDiv = document.getElementById('filter-results');
        if (resultsDiv) {
            resultsDiv.innerHTML = `<span class="text-red-600 font-medium">${message}</span>`;
        }
    }

    // Animation methods
    animateInputFocus(input) {
        input.style.transform = 'scale(1.02)';
        input.style.transition = 'all 0.3s ease';
    }

    animateInputBlur(input) {
        input.style.transform = 'scale(1)';
    }

    animateCardHover(card, isHover) {
        if (isHover) {
            card.style.transform = 'translateY(-2px) scale(1.02)';
        } else if (!card.classList.contains('selected')) {
            card.style.transform = 'translateY(0) scale(1)';
        }
    }

    animateSelection(card) {
        card.style.transform = 'translateY(-4px) scale(1.05)';
        card.setAttribute('aria-checked', 'true');
        
        // Add selected styling
        card.classList.add('border-success', 'bg-green-50');
        card.style.boxShadow = '0 10px 25px -3px rgba(34, 197, 94, 0.3)';
        
        // Pulse effect
        card.classList.add('pulse-success');
        setTimeout(() => {
            card.classList.remove('pulse-success');
        }, 600);
    }

    animateDeselection(card) {
        card.style.transform = 'translateY(0) scale(1)';
        card.setAttribute('aria-checked', 'false');
        
        // Remove selected styling
        card.classList.remove('border-success', 'bg-green-50');
        card.style.boxShadow = '';
    }

    animateSubmitButton(button) {
        button.style.transform = 'scale(0.95)';
        button.innerHTML = `
            <div class="w-6 h-6 bg-white/20 rounded-full flex items-center justify-center">
                <svg class="w-4 h-4 animate-spin text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"></path>
                </svg>
            </div>
            جاري الإضافة...
        `;
        // Don't disable the button - let the form submit
        // button.disabled = true;
    }

    // Validation methods
    validateSubjectName(input) {
        const value = input.value.trim();
        if (value.length < 2) {
            this.showFieldError(input, 'اسم المادة يجب أن يكون أكثر من حرفين');
        } else {
            this.clearFieldError(input);
        }
    }

    showFieldError(input, message) {
        this.clearFieldError(input);
        const errorDiv = document.createElement('div');
        errorDiv.className = 'text-red-500 text-sm mt-1 error-message';
        errorDiv.textContent = message;
        input.parentElement.appendChild(errorDiv);
        input.classList.add('border-red-500');
    }

    clearFieldError(input) {
        const errorMsg = input.parentElement.querySelector('.error-message');
        if (errorMsg) {
            errorMsg.remove();
        }
        input.classList.remove('border-red-500');
    }

    showTeacherError(message) {
        const teacherSection = document.querySelector('input[name="teacher_ids"]').closest('.space-y-4');
        const existingError = teacherSection.querySelector('.teacher-error');
        if (existingError) existingError.remove();
        
        const errorDiv = document.createElement('div');
        errorDiv.className = 'text-red-500 text-sm bg-red-50 border border-red-200 rounded-lg p-2 teacher-error';
        errorDiv.textContent = message;
        teacherSection.appendChild(errorDiv);
    }

    showClassroomError(message) {
        const classroomSection = document.getElementById('selected-classes');
        classroomSection.innerHTML = `<span class="text-red-500">${message}</span>`;
        classroomSection.classList.add('border-red-200', 'bg-red-50');
    }

    showValidationErrors() {
        // Scroll to first error
        const firstError = document.querySelector('.error-message, .teacher-error');
        if (firstError) {
            firstError.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
    }
}

// Initialize when DOM is loaded with performance optimization
document.addEventListener('DOMContentLoaded', () => {
    // Add loading indicator
    const loadingIndicator = document.createElement('div');
    loadingIndicator.className = 'fixed top-4 right-4 bg-primary text-white px-4 py-2 rounded-lg shadow-lg z-50 animate-fade-in';
    loadingIndicator.innerHTML = `
        <div class="flex items-center gap-2">
            <svg class="w-4 h-4 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"></path>
            </svg>
            <span>جاري التحميل...</span>
        </div>
    `;
    document.body.appendChild(loadingIndicator);
    
    // Initialize manager
    const manager = new SubjectAddManager();
    
    // Remove loading indicator after initialization
    setTimeout(() => {
        loadingIndicator.remove();
    }, 500);
    
    // Add keyboard shortcuts
    document.addEventListener('keydown', (e) => {
        // Ctrl/Cmd + Enter to submit form
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
            e.preventDefault();
            const submitBtn = document.querySelector('button[type="submit"]');
            if (submitBtn && !submitBtn.disabled) {
                submitBtn.click();
            }
        }
        
        // Escape to clear form
        if (e.key === 'Escape') {
            const nameInput = document.getElementById('name');
            if (nameInput && document.activeElement === nameInput) {
                nameInput.blur();
            }
        }
    });
    
    // Add performance monitoring
    if ('performance' in window) {
        window.addEventListener('load', () => {
            const loadTime = performance.now();
            console.log(`صفحة إضافة المادة تم تحميلها في ${Math.round(loadTime)}ms`);
        });
    }
});
