// La galerie conserve des liens directs vers les photos sans JavaScript.
const photoLinks = [...document.querySelectorAll('.gallery-open')];
const viewer = document.querySelector('.photo-dialog');
if (photoLinks.length && typeof viewer.showModal === 'function') {
  let position = 0;
  let opener;
  const photo = viewer.querySelector('.photo-full');
  const caption = viewer.querySelector('#photo-caption');
  function displayPhoto(index) {
    position = (index + photoLinks.length) % photoLinks.length;
    const link = photoLinks[position];
    photo.src = link.href;
    photo.alt = link.querySelector('img').alt;
    caption.textContent = (position + 1) + ' / ' + photoLinks.length + ' · ' + photo.alt;
  }
  photoLinks.forEach((link, index) => link.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    opener = link;
    displayPhoto(index);
    viewer.showModal();
  }));
  viewer.querySelector('.photo-close').addEventListener('click', () => viewer.close());
  viewer.addEventListener('click', event => {
    const step = event.target.closest('[data-step]');
    if (step) displayPhoto(position + Number(step.dataset.step));
    if (event.target === viewer) viewer.close();
  });
  viewer.addEventListener('keydown', event => {
    if (event.key === 'ArrowRight') displayPhoto(position + 1);
    if (event.key === 'ArrowLeft') displayPhoto(position - 1);
  });
  viewer.addEventListener('close', () => opener?.focus({ preventScroll: true }));
}

// Les témoignages restent lisibles en liste en l’absence de script.
const reviews = [...document.querySelectorAll('.guest-review')];
const reviewControls = document.querySelector('.review-controls');
if (reviewControls && reviews.length > 1) {
  let current = 0;
  function displayReview(index) {
    current = (index + reviews.length) % reviews.length;
    reviews.forEach((review, i) => { review.hidden = i !== current; });
    reviewControls.querySelector('span').textContent = (current + 1) + ' / ' + reviews.length;
  }
  reviewControls.hidden = false;
  displayReview(0);
  reviewControls.addEventListener('click', event => {
    const step = event.target.closest('[data-step]');
    if (step) displayReview(current + Number(step.dataset.step));
  });
}

// Les valeurs finales sont présentes dans le HTML pour les lecteurs d’écran.
const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');
if (!motionPreference.matches && 'IntersectionObserver' in window) {
  const counterObserver = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const element = entry.target;
      counterObserver.unobserve(element);
      const total = Number(element.textContent.trim());
      const accessible = document.createElement('span');
      accessible.className = 'sr-only';
      accessible.textContent = element.textContent;
      const animated = document.createElement('span');
      animated.setAttribute('aria-hidden', 'true');
      element.replaceChildren(accessible, animated);
      const start = performance.now();
      function frame(now) {
        const progress = motionPreference.matches ? 1 : Math.min(1, (now - start) / 540);
        animated.textContent = Math.round(total * (1 - (1 - progress) ** 2));
        if (progress < 1) requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame);
    }
  });
  document.querySelectorAll('[data-count]').forEach(el => counterObserver.observe(el));
}
