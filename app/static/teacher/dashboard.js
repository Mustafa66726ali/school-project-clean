// لوحة المدرّس - سكربت الواجهة (تصميم جديد بلا مخططات)
(function(){
  'use strict';

  function readData(){
    const el = document.getElementById('teacher-dash-data');
    if(!el) return {subjects:0, classrooms:0, exams:0};
    try { return JSON.parse(el.textContent || '{}'); } catch(e){ return {subjects:0, classrooms:0, exams:0}; }
  }

  function animateCounters(){
    const nodes = document.querySelectorAll('.kpi-val[data-count]');
    nodes.forEach(node => {
      const target = Number(node.getAttribute('data-count')) || 0;
      const duration = 800; // ms
      const start = performance.now();
      const from = 0;
      function tick(now){
        const p = Math.min(1, (now - start)/duration);
        const eased = p<.5 ? 2*p*p : -1+(4-2*p)*p; // easeInOut
        const value = Math.round(from + (target - from) * eased);
        node.textContent = value;
        if(p < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    });
  }

  function setupSidebarToggle(){
    const toggles = document.querySelectorAll('.sb-toggle');
    const sidebar = document.querySelector('.sidebar');
    const overlay = document.querySelector('.sb-overlay');
    if(!sidebar) return;

    function open(){
      sidebar.classList.add('open');
      if(overlay) overlay.classList.add('show');
      document.body.style.overflow = 'hidden';
    }
    function close(){
      sidebar.classList.remove('open');
      if(overlay) overlay.classList.remove('show');
      document.body.style.overflow = '';
    }
    function toggle(){ sidebar.classList.contains('open') ? close() : open(); }

    toggles.forEach(btn => btn.addEventListener('click', toggle));
    if(overlay) overlay.addEventListener('click', close);
    document.addEventListener('keydown', (e)=>{ if(e.key === 'Escape') close(); });
  }

  function animateRings(){
    const R = 54; // من الـ SVG
    const C = 2 * Math.PI * R; // 339 تقريباً
    document.querySelectorAll('.c-ring').forEach(card => {
      const pct = Math.max(0, Math.min(100, Number(card.getAttribute('data-pct')) || 0));
      const circle = card.querySelector('circle.fg');
      if(!circle) return;
      circle.style.strokeDasharray = String(C);
      circle.style.strokeDashoffset = String(C);
      const targetOffset = C * (1 - pct/100);
      const duration = 900;
      const start = performance.now();
      function tick(now){
        const p = Math.min(1, (now - start)/duration);
        const eased = p<.5 ? 2*p*p : -1+(4-2*p)*p;
        const val = C - (C - targetOffset) * eased;
        circle.style.strokeDashoffset = String(val);
        if(p < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    });
  }

  document.addEventListener('DOMContentLoaded', function(){
    readData(); // احتفظنا بالوظيفة لتمهيد أي استخدام لاحق
    animateCounters();
    setupSidebarToggle();
    animateRings();
  });
})();
