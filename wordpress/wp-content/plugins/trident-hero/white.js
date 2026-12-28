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
  const hero = document.querySelector('.tr-crowns');
  const motion = document.querySelector('.tr-motion');
  if (hero && motion) {
    const art = hero.closest('.tr-art');
    const beam = hero.querySelector('#tr-beam');
    const crowns = hero.querySelectorAll('.tr-crown');
    // Left/right pairs, from canines to central incisors. Units follow the SVG viewBox.
    const centers = [206, 1053, 332, 930, 519, 745];
    // Use the page's starting positions for both the static and animated row.
    const positions = Array.from(crowns, crown => crown.transform.baseVal.getItem(0).matrix);
    const inset = positions.map(matrix => matrix.e);
    const height = positions.map(matrix => -matrix.f);
    const lights = hero.querySelectorAll('.softbox');
    const glows = hero.querySelectorAll('.glow');
    const phases = [.24, 3.40, 2.13, 5.17, 4.29, 1.12];
    const lifts = [12, 12, 9, 9, 6, 6];
    const tilts = [1.65, 1.65, 1.1, 1.1, .6, .6];
    const pointer = matchMedia('(hover: hover) and (pointer: fine)');
    let enabled = !reduced.matches;
    let inView = hero.getBoundingClientRect().top < innerHeight;
    let frame, last = 0, elapsed = 0;
    let target = 628, x = target, strength = 0, hovering = false;

    art.addEventListener('pointermove', event => {
      if (!enabled || reduced.matches || event.pointerType !== 'mouse' || !pointer.matches) return;
      const box = hero.getBoundingClientRect();
      target = -452 + (event.clientX - box.left) * 2160 / box.width;
      if (!strength) x = target;
      hovering = true;
    });
    art.addEventListener('pointerleave', () => { hovering = false; });

    function draw(now) {
      const dt = last ? Math.min(now - last, 60) : 0;
      last = now;
      elapsed += dt;
      const t = elapsed * Math.PI / 6000 + .48;
      const sweep = 628 - 850 * Math.cos(t + 1.26);
      crowns.forEach((crown, i) => {
        const a = phases[i];
        const q = (i < 4 ? 2 : 1) * t + a;
        const dy = height[i] + .72 * lifts[i] * (.82 * Math.sin(q) + .18 * Math.sin(3*t - a));
        const angle = tilts[i] * (.8 * Math.sin(q + .91) + .2 * Math.sin(t - 2*a));
        if (i === 0 || i === 5) {
          const s = glows[i === 0 ? 0 : 1];
          const px = i===0 ? 216 : 766, py = i===0 ? 480 : 474;
          s.setAttribute('transform','translate('+inset[i]+' '+(-dy)+') rotate('+(-angle)+' '+centers[i]+' 620) translate('+px+' '+py+')');
          s.setAttribute('opacity',.12+.78*Math.exp(-Math.pow((sweep-px-inset[i])/155,2)));
        }
        const distance = sweep - centers[i] - inset[i];
        const offset = centers[i] + distance * .61;
        lights[i].setAttribute('transform','translate('+offset+' 620) skewX('+(-15+5*Math.sin(t+a))+')');
        lights[i].setAttribute('opacity',.86*Math.exp(-distance*distance/91000));
        crown.setAttribute('transform', `translate(${inset[i]} ${-dy}) rotate(${-angle} ${centers[i]} 620)`);
      });
      if (hovering || strength) {
        x += (target - x) * (1 - Math.exp(-dt / 85));
        strength += (Number(hovering) - strength) * (1 - Math.exp(-dt / 130));
        if (!hovering && strength < .002) strength = 0;
        beam.setAttribute('transform', `translate(${x} 620)`);
        beam.setAttribute('opacity', strength);
      }
      if (enabled && inView && !document.hidden) frame = requestAnimationFrame(draw);
    }

    function syncHero() {
      cancelAnimationFrame(frame);
      last = 0;
      if (enabled && inView && !document.hidden) {
        frame = requestAnimationFrame(draw);
      } else {
        hovering = false;
        strength = 0;
        beam.setAttribute('opacity', 0);
      }
      motion.classList.toggle('playing', enabled);
      motion.setAttribute('aria-label', enabled ? 'Приостановить анимацию' : 'Воспроизвести анимацию');
    }
    if (!enabled) draw(0);
    motion.hidden = false;
    motion.addEventListener('click', () => {
      enabled = !enabled;
      syncHero();
    });
    reduced.addEventListener('change', () => {
      enabled = !reduced.matches;
      syncHero();
    });
    document.addEventListener('visibilitychange', syncHero);
    window.addEventListener('pageshow', syncHero);
    new IntersectionObserver(entries => {
      inView = entries[entries.length - 1].isIntersecting;
      syncHero();
    }).observe(hero);
    syncHero();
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
