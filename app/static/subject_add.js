// subject_add.js
// واجهة عصرية لإضافة مادة دراسية

document.addEventListener('DOMContentLoaded', function() {
    // تأثير متحرك على إدخال اسم المادة
    const nameInput = document.getElementById('name');
    if (nameInput) {
        nameInput.addEventListener('focus', function() {
            this.parentElement.classList.add('input-focused');
        });
        nameInput.addEventListener('blur', function() {
            this.parentElement.classList.remove('input-focused');
        });
    }

        // اختيار الفصول عبر الأيقونات التفاعلية
    const classroomIcons = document.querySelectorAll('.classroom-icon');
    const hiddenInput = document.getElementById('classrooms');
    const selectedClassesDiv = document.getElementById('selected-classes');
    let selectedIds = [];
    function updateSelected() {
        hiddenInput.value = selectedIds.join(',');
        if (selectedIds.length === 0) {
            selectedClassesDiv.textContent = 'لم يتم اختيار فصول بعد';
        } else {
            let labels = Array.from(classroomIcons)
                .filter(icon => icon.classList.contains('selected'))
                .map(icon => icon.querySelector('.label').textContent.replace(/\n/g, ' '));
            selectedClassesDiv.textContent = labels.join('، ');
        }
    }
    classroomIcons.forEach(icon => {
        icon.addEventListener('click', function() {
            const id = this.getAttribute('data-id');
            if (this.classList.contains('selected')) {
                this.classList.remove('selected');
                selectedIds = selectedIds.filter(x => x !== id);
            } else {
                this.classList.add('selected');
                selectedIds.push(id);
            }
            updateSelected();
        });
        icon.addEventListener('keydown', function(e) {
            if (e.key === ' ' || e.key === 'Enter') {
                e.preventDefault();
                this.click();
            }
        });
    });
    updateSelected();

    // زر إرسال متحرك
    const submitBtn = document.querySelector('button[type="submit"]');
    if (submitBtn) {
        submitBtn.addEventListener('mouseenter', function() {
            this.classList.add('btn-animate');
        });
        submitBtn.addEventListener('mouseleave', function() {
            this.classList.remove('btn-animate');
        });
    }
});
