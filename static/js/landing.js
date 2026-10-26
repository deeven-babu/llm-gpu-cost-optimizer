/* Landing page robot interaction — visual only, no libraries.
   Cursor-follow tilt + button hover/click states; navigation is
   never delayed (links proceed naturally). */
const hero = document.getElementById('landingHero');
const heroTilt = hero ? hero.querySelector('.bot-tilt') : null;
const getStarted = document.getElementById('ctaGetStarted');
const signIn = document.getElementById('ctaSignIn');

const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const finePointer = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

/* Subtle cursor-follow tilt on the robot (max ~6deg, rAF-throttled). */
if (hero && heroTilt && finePointer && !reducedMotion) {
  const MAX_TILT = 6;
  let tiltRaf = null;
  hero.addEventListener('pointermove', (e) => {
    if (tiltRaf) return;
    tiltRaf = requestAnimationFrame(() => {
      tiltRaf = null;
      const rect = hero.getBoundingClientRect();
      const px = (e.clientX - rect.left) / rect.width - 0.5;
      const py = (e.clientY - rect.top) / rect.height - 0.5;
      heroTilt.style.transform =
        `rotateY(${(px * MAX_TILT * 2).toFixed(2)}deg) rotateX(${(-py * MAX_TILT * 2).toFixed(2)}deg)`;
    });
  });
  hero.addEventListener('pointerleave', () => {
    if (tiltRaf) { cancelAnimationFrame(tiltRaf); tiltRaf = null; }
    heroTilt.style.transform = '';
  });
}

/* Hover/focus states per CTA; click just brightens, then navigation happens. */
function bindCta(el, className) {
  if (!el || !hero) return;
  el.addEventListener('mouseenter', () => hero.classList.add(className));
  el.addEventListener('mouseleave', () => hero.classList.remove(className));
  el.addEventListener('focus', () => hero.classList.add(className));
  el.addEventListener('blur', () => hero.classList.remove(className));
  el.addEventListener('click', () => {
    hero.classList.remove('cta-get', 'cta-signin');
    hero.classList.add('cta-click');
  });
}

bindCta(getStarted, 'cta-get');
bindCta(signIn, 'cta-signin');