(() => {
  const menu = document.querySelector('.tr-white .tr-menu');
  const works = document.querySelector('.tr-works');
  const close = () => {
    works.open = false;
    menu.setAttribute('aria-expanded', 'false');
  };
  menu.addEventListener('click', () => {
    if (menu.getAttribute('aria-expanded') === 'true') close();
    else menu.setAttribute('aria-expanded', 'true');
  });
  document.addEventListener('click', event => {
    if (!menu.contains(event.target) && !works.contains(event.target)) close();
  });
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    if (works.open) {
      works.open = false;
      works.querySelector('summary').focus();
    } else if (menu.getAttribute('aria-expanded') === 'true') {
      close();
      menu.focus();
    }
  });

  const scene = document.querySelector('.tr-precision');
  const clip = scene.querySelector('video');
  const button = scene.querySelector('.tr-play');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const hero = document.querySelector('.tr-art video');
  const motion = document.querySelector('.tr-motion');
  if (hero && motion) {
    let inView = false;
    let enabled = !reduced.matches;
    hero.muted = true;
    motion.hidden = false;
    function updateMotion() {
      motion.classList.toggle('playing', !hero.paused);
      motion.setAttribute('aria-label', hero.paused ? 'Воспроизвести анимацию' : 'Приостановить анимацию');
    }
    function syncHero() {
      if (enabled && inView && !document.hidden) hero.play().catch(updateMotion);
      else hero.pause();
    }
    motion.addEventListener('click', () => {
      enabled = hero.paused;
      syncHero();
    });
    hero.addEventListener('play', updateMotion);
    hero.addEventListener('pause', updateMotion);
    reduced.addEventListener('change', () => {
      enabled = !reduced.matches;
      syncHero();
    });
    document.addEventListener('visibilitychange', syncHero);
    new IntersectionObserver(entries => {
      inView = entries[entries.length - 1].isIntersecting;
      syncHero();
    }).observe(hero);
  }
  let visible = false;
  let pausedByUser = false;
  clip.muted = true;
  clip.playsInline = true;
  function controls() {
    scene.classList.toggle('playing', !clip.paused);
    scene.classList.toggle('ended', clip.ended);
    button.setAttribute('aria-label', clip.ended ? 'Смотреть ещё раз' : clip.paused ? 'Воспроизвести' : 'Пауза');
  }
  function start() {
    clip.play().catch(controls);
  }
  function sync() {
    if (!visible || document.hidden) clip.pause();
    else if (!reduced.matches && !pausedByUser && !clip.ended && clip.paused) start();
  }
  button.addEventListener('click', () => {
    pausedByUser = !clip.paused;
    if (pausedByUser) return clip.pause();
    if (clip.ended) {
      scene.classList.remove('finale');
      clip.currentTime = 0;
    }
    start();
  });
  clip.addEventListener('timeupdate', () => scene.classList.toggle('finale', clip.currentTime >= 5.2));
  clip.addEventListener('ended', () => {
    scene.classList.add('finale');
    controls();
  });
  clip.addEventListener('play', controls);
  clip.addEventListener('pause', controls);
  document.addEventListener('visibilitychange', sync);
  new IntersectionObserver(entries => {
    const ratio = entries[entries.length - 1].intersectionRatio;
    if (ratio > 0 && !reduced.matches) clip.preload = 'auto';
    // Start halfway in and avoid pausing on small scroll reversals.
    visible = ratio >= .5 || (visible && ratio >= .15);
    sync();
    if (ratio < .01 && !pausedByUser && clip.currentTime > 0) {
      clip.currentTime = 0;
      scene.classList.remove('finale');
      controls();
    }
  }, {threshold: [.01, .15, .5]}).observe(scene);
})();
