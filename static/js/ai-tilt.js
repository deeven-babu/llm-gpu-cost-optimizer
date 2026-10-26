/* ============================================================
   LLM GPU Cost Optimizer — PHASE 13
   Lightweight 3D card tilt (CSS perspective wrapper)
   ------------------------------------------------------------
   - subtle rotateX (max ±4deg) and rotateY (max ±6deg)
   - slight translateZ lift + soft shadow movement
   - fine pointers only — disabled on touch devices
   - prefers-reduced-motion: no tilt, plain hover styles remain
   ============================================================ */
(function () {
  'use strict';

  if (!window.requestAnimationFrame) return;
  var finePointer = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!finePointer || reduceMotion) return;

  var cards = document.querySelectorAll('[data-tilt]');

  function apply(card) {
    var raf = null;

    function onMove(e) {
      if (raf) return;
      raf = requestAnimationFrame(function () {
        raf = null;
        var r = card.getBoundingClientRect();
        if (r.width < 40) return;
        var px = (e.clientX - r.left) / r.width - 0.5;
        var py = (e.clientY - r.top) / r.height - 0.5;
        var rx = (-py * 8).toFixed(2);   /* ±4deg */
        var ry = (px * 12).toFixed(2);   /* ±6deg */
        var tz = Math.min(8, (Math.abs(px) * 34 + Math.abs(py) * 34)).toFixed(1);
        var shadowDepth = (0.30 + Math.min(0.3, Math.abs(px) + Math.abs(py)) * 0.5);
        card.classList.add('is-tilting');
        card.style.transform =
          'perspective(900px) rotateX(' + rx + 'deg) rotateY(' + ry + 'deg) translateZ(' + tz + 'px)';
        card.style.boxShadow =
          '0 22px 44px rgba(35,33,28,' + shadowDepth.toFixed(2) + ')';
      });
    }

    function onLeave() {
      if (raf) { cancelAnimationFrame(raf); raf = null; }
      card.classList.remove('is-tilting');
      card.style.transform = '';
      card.style.boxShadow = '';
    }

    card.addEventListener('pointermove', onMove, { passive: true });
    card.addEventListener('pointerleave', onLeave, { passive: true });
  }

  cards.forEach(apply);
})();