(function () {
  var ENDPOINTS = {
    booking: 'https://formspree.io/f/mbgdblae',
    international: 'https://formspree.io/f/xnpjrnbk',
    referral: 'https://formspree.io/f/mjygzken',
    feedback: 'https://formspree.io/f/xdeajkwn',
    careers: 'https://formspree.io/f/xaeqknpy'
  };
  window.NIVAM_FORMS = ENDPOINTS;

  window.nivamSend = function (form, data) {
    var body = Object.assign({ _subject: 'Nivam website: ' + form + ' (' + (document.title || location.pathname) + ')', page: location.href }, data);
    return fetch(ENDPOINTS[form], { method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) { if (!r.ok) throw new Error('send failed'); return r; });
  };

  function labelFor(el) {
    var l = el.closest('label');
    if (l) {
      for (var i = 0; i < l.childNodes.length; i++) {
        var n = l.childNodes[i];
        if (n.nodeType === 3 && n.textContent.trim()) return n.textContent.trim();
      }
      var s = l.querySelector('span');
      if (s && el.type === 'checkbox') return 'Consent';
    }
    return el.name || el.placeholder || el.type || 'Field';
  }

  function note(box, text, ok) {
    var p = box.querySelector('[data-nivam-msg]');
    if (!p) { p = document.createElement('p'); p.setAttribute('data-nivam-msg', ''); p.style.cssText = 'grid-column:1/-1;margin:0;font-size:15px;line-height:1.5;font-family:"DM Sans",sans-serif'; box.appendChild(p); }
    p.style.color = ok ? '#3A6795' : '#B03A18';
    p.textContent = text;
  }

  document.addEventListener('click', function (e) {
    var btn = e.target.closest && e.target.closest('button[data-form]');
    if (!btn) return;
    e.preventDefault();
    var form = btn.getAttribute('data-form');
    var box = btn.parentElement;
    var data = {}, hasContact = false, consentMissing = false;
    box.querySelectorAll('input, select, textarea').forEach(function (el) {
      if (el.type === 'file' || el.type === 'hidden' || el.type === 'button') return;
      var key = labelFor(el), val;
      if (el.type === 'checkbox') { val = el.checked ? 'Yes' : 'No'; if (key === 'Consent' && !el.checked) consentMissing = true; }
      else val = (el.value || '').trim();
      if ((el.type === 'tel' || el.type === 'email') && val) hasContact = true;
      if (data[key]) key = key + ' (2)';
      data[key] = val;
    });
    if (!hasContact) return note(box, 'Please give a phone number or an email address so we can reach you.');
    if (consentMissing) return note(box, 'Please tick the consent box so we can contact you.');
    btn.disabled = true; var label = btn.textContent; btn.textContent = 'Sending…';
    window.nivamSend(form, data).then(function () {
      var done = document.createElement('div');
      done.style.cssText = 'padding:28px 0;font-family:"DM Sans",sans-serif;text-align:left';
      done.innerHTML = '<p style="font-family:Marcellus,serif;font-size:26px;line-height:1.2;margin:0 0 10px;color:inherit">Thank you.</p><p style="font-size:16px;line-height:1.6;margin:0;color:inherit">' + (form === 'careers' ? 'We have your message and will reply by email.' : form === 'referral' ? 'We have your referral and will be in touch, the same day for urgent cases.' : 'We have your details. A coordinator will call you back within one working day.') + '</p>';
      box.style.display = 'none';
      box.parentNode.insertBefore(done, box.nextSibling);
    }).catch(function () {
      btn.disabled = false; btn.textContent = label;
      note(box, 'Sorry, that did not send. Please try again, or call or WhatsApp us.');
    });
  });
})();
