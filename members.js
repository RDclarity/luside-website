// Lusides Wissensarchiv: Mitglieder-Freischaltung per E-Mail-Link (Edge Function lusides-members).
// Der Zugangs-Token kommt einmalig über ?m=… aus der E-Mail und wird lokal gespeichert.
(function(){
  var cfg = window.LUSIDES_SUPABASE;
  var KEY = 'lusides_member';
  var URL_FN = cfg ? cfg.url + '/functions/v1/lusides-members' : '';
  function store(v){ try{ if(v) localStorage.setItem(KEY, v); else localStorage.removeItem(KEY); }catch(e){} }
  function token(){ try{ return localStorage.getItem(KEY); }catch(e){ return null; } }
  function call(body){
    return fetch(URL_FN, { method: 'POST', headers: { 'Content-Type': 'application/json', apikey: cfg.anonKey, Authorization: 'Bearer ' + cfg.anonKey }, body: JSON.stringify(body) })
      .then(function(r){ return r.json().catch(function(){ return {}; }).then(function(d){ d._status = r.status; d._ok = r.ok; return d; }); });
  }
  function esc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, function(c){ return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }

  // Token aus dem Link übernehmen und aus der Adresse entfernen
  var m = (location.search.match(/[?&]m=([0-9a-f]{48})/) || [])[1];
  if(m){ store(m); try{ history.replaceState(null, '', location.pathname + location.hash); }catch(e){} }

  var page = document.body.getAttribute('data-slug') || '';
  var premium = document.getElementById('premium');
  var log = function(t){ if(window.lusidesLogConversion) window.lusidesLogConversion(t); };

  function unlockedView(email){
    document.querySelectorAll('[data-member-hide]').forEach(function(el){ el.hidden = true; });
    document.querySelectorAll('[data-member-show]').forEach(function(el){
      el.hidden = false;
      var e = el.querySelector('[data-member-email]'); if(e) e.textContent = email || '';
    });
  }

  // Premium-Inhalt laden (nur auf Artikelseiten)
  function loadPremium(){
    var t = token();
    if(!t || !cfg) return;
    call(t && page ? { action: 'content', token: t, slug: page, lang: 'de' } : { action: 'check', token: t }).then(function(d){
      if(d._status === 401){ store(null); return; }
      if(!d._ok) return;
      unlockedView(d.email);
      if(premium && d.html){
        var box = premium.querySelector('.premium-content');
        box.innerHTML = '<span class="member-badge">✓ Freigeschaltet für ' + esc(d.email) + '</span>' + d.html;
        box.hidden = false;
      }
    }).catch(function(){});
  }

  // Anmeldeformulare (Artikel + Übersicht)
  document.querySelectorAll('form[data-join]').forEach(function(form){
    var note = form.querySelector('.gate-note');
    var btn = form.querySelector('button[type=submit]');
    var busy = false;
    function show(text, ok){ note.textContent = text; note.className = 'gate-note ' + (ok ? 'ok' : 'err'); }
    form.addEventListener('submit', function(e){
      e.preventDefault();
      if(busy) return;
      var email = form.email.value.trim();
      if(!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)){ show('Bitte gib eine gültige E-Mail-Adresse an.', false); form.email.focus(); return; }
      if(!form.consent.checked){ show('Bitte bestätige die Einwilligung.', false); form.consent.focus(); return; }
      if(!cfg){ show('Gerade nicht verfügbar. Bitte schreib an inquiry@lusides.com.', false); return; }
      busy = true; btn.disabled = true; show('Einen Moment …', true);
      call({ action: 'join', email: email, name: form.name ? form.name.value.trim() : '', consent: true, slug: page || null, lang: 'de', return_url: location.origin + location.pathname })
        .then(function(d){
          busy = false; btn.disabled = false;
          if(!d._ok){ show(d._status === 429 ? 'Zu viele Versuche. Bitte versuche es später erneut.' : 'Das hat nicht geklappt. Bitte versuche es erneut oder schreib an inquiry@lusides.com.', false); return; }
          form.querySelectorAll('input, button').forEach(function(el){ el.disabled = true; });
          show('Fast geschafft: Wir haben dir einen Freischalt-Link an ' + email + ' geschickt. Bitte auch im Spam-Ordner nachsehen.', true);
          log('member_join');
        })
        .catch(function(){ busy = false; btn.disabled = false; show('Netzwerkfehler. Bitte versuche es erneut.', false); });
    });
  });

  loadPremium();
})();
