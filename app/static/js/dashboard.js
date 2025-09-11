async function refreshOnregBadge(){
  try{
    const r = await fetch('/admin/api/online-registrations/new_count', { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
    const data = await r.json();
    const el = document.getElementById('onreg-badge');
    if(!el) return;
    if(r.ok && data && data.success){
      const c = parseInt(data.count||0);
      if(c>0){ el.textContent = c; el.style.display = 'inline-block'; }
      else { el.style.display = 'none'; }
    }
  }catch(e){ /* ignore */ }
}
window.refreshOnregBadge = refreshOnregBadge;

document.addEventListener('DOMContentLoaded', ()=>{
  refreshOnregBadge();
  setInterval(refreshOnregBadge, 30000);
});
