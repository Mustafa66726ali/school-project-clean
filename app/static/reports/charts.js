(function(window){
  const ReportCharts = {
    instances: new Map(),

    register: function(canvasId, selectId, buildConfig){
      const canvas = document.getElementById(canvasId);
      const select = typeof selectId === 'string' ? document.getElementById(selectId) : selectId;
      if(!canvas || !select){
        console.warn('ReportCharts.register: عنصر غير موجود', {canvasId, selectId});
        return;
      }

      const createOrUpdate = () => {
        const type = select.value;
        const cfg = buildConfig(type) || {};
        // تدمير الرسم السابق إن وُجد
        const prev = this.instances.get(canvasId);
        if(prev){ prev.destroy(); }
        // أنشئ الرسم الجديد
        const chart = new Chart(canvas.getContext('2d'), {
          type: cfg.type || type,
          data: cfg.data || {},
          options: cfg.options || {responsive:true, plugins:{legend:{position:'bottom'}}}
        });
        this.instances.set(canvasId, chart);
      };

      // حدث التغيير
      select.addEventListener('change', createOrUpdate);
      // إنطلاق أولي
      createOrUpdate();

      return {
        update: createOrUpdate,
        destroy: () => {
          const c = this.instances.get(canvasId);
          if(c){ c.destroy(); this.instances.delete(canvasId); }
        }
      };
    }
  };

  window.ReportCharts = ReportCharts;
  
  // أدوات PDF: فتح ومعاينة + تنزيل تلقائي
  const ReportPDF = {
    addOrUpdateQueryParam(url, key, value){
      try{
        const u = new URL(url, window.location.origin);
        u.searchParams.set(key, value);
        return u.toString();
      }catch(e){
        // fallback للروابط النسبية البسيطة
        const hasQ = url.includes('?');
        const sep = hasQ ? '&' : '?';
        const re = new RegExp('([?&])'+key+'=[^&]*');
        if(re.test(url)) return url.replace(re, '$1'+key+'='+encodeURIComponent(value));
        return url + sep + key + '=' + encodeURIComponent(value);
      }
    },
    openAndDownload(href){
      // افتح المعاينة في تبويب جديد
      window.open(href, '_blank', 'noopener');
      // أطلق التنزيل في الخلفية عبر iframe خفي
      const downloadUrl = this.addOrUpdateQueryParam(href, 'dl', '1');
      const iframe = document.createElement('iframe');
      iframe.style.display = 'none';
      iframe.src = downloadUrl;
      document.body.appendChild(iframe);
      // تنظيف بعد مدة قصيرة
      setTimeout(()=>{ try{ document.body.removeChild(iframe); }catch(_){} }, 5000);
    },
    bind(){
      document.querySelectorAll('a.pdf-open-download').forEach(a=>{
        if(a.dataset.boundPdf === '1') return;
        a.addEventListener('click', (e)=>{
          // اسمح بالتحكم من لوحة المفاتيح مع modifiers
          if(e.ctrlKey || e.shiftKey || e.metaKey) return;
          e.preventDefault();
          const href = a.getAttribute('href');
          if(!href) return;
          ReportPDF.openAndDownload(href);
        });
        a.dataset.boundPdf = '1';
      });
    }
  };
  
  window.ReportPDF = ReportPDF;
  
  // ربط تلقائي عند الجاهزية
  if(document.readyState === 'loading'){
    document.addEventListener('DOMContentLoaded', ()=>{ ReportPDF.bind(); });
  }else{
    ReportPDF.bind();
  }

  // طباعة الرسوم البيانية: تحويل canvas إلى صورة قبل الطباعة ثم الإرجاع بعد الطباعة
  const PrintCharts = {
    // يحتفظ بعناصر الصورة التي تم إنشاؤها لكل كانفاس
    images: new Map(),
    toImage(canvas){
      try{
        // إن توفّر واجهة Chart، فضّل toBase64Image للحصول على مخرجات أدق
        const chart = ReportCharts && ReportCharts.instances && ReportCharts.instances.size
          ? ReportCharts.instances.get(canvas.id)
          : null;
        const dataUrl = chart && typeof chart.toBase64Image === 'function'
          ? chart.toBase64Image()
          : (canvas.toDataURL ? canvas.toDataURL('image/png') : null);
        if(!dataUrl) return null;
        const img = document.createElement('img');
        img.src = dataUrl;
        img.alt = 'Chart Image';
        img.className = 'chart-print-image';
        img.style.maxWidth = '100%';
        img.style.height = 'auto';
        return img;
      }catch(_){ return null; }
    },
    before(){
      // حول كل canvas رسم بياني إلى صورة لطباعتها بوضوح
      document.querySelectorAll('canvas').forEach(cv=>{
        // تخطّى إن كان قد عُوِض مسبقًا
        if(this.images.has(cv)) return;
        const img = this.toImage(cv);
        if(img){
          cv.style.display = 'none';
          cv.insertAdjacentElement('afterend', img);
          this.images.set(cv, img);
        }
      });
    },
    after(){
      // أعد الحالة: احذف الصور وأظهر الكانفاس
      this.images.forEach((img, cv)=>{
        try{ if(img && img.parentNode){ img.parentNode.removeChild(img); } }catch(_){ }
        try{ cv.style.display = ''; }catch(_){ }
      });
      this.images.clear();
    },
    bind(){
      // أحداث الطباعة التقليدية
      window.addEventListener('beforeprint', ()=> this.before());
      window.addEventListener('afterprint', ()=> this.after());
      // دعم matchMedia للطباعة (لبعض المتصفحات)
      if(window.matchMedia){
        const mql = window.matchMedia('print');
        if(typeof mql.addListener === 'function'){
          mql.addListener(e=>{ e.matches ? this.before() : this.after(); });
        }else if(typeof mql.addEventListener === 'function'){
          mql.addEventListener('change', e=>{ e.matches ? this.before() : this.after(); });
        }
      }
    }
  };
  PrintCharts.bind();
})(window);
