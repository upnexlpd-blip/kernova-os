(() => {
  'use strict';

  const home = document.getElementById('home-view');
  const canvas = document.getElementById('home-wallpaper');
  const context = canvas.getContext('2d', { alpha: false });
  const background = document.createElement('canvas');
  const art = background.getContext('2d', { alpha: false });
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const circle = 2 * Math.PI;
  let scene;
  let animate;
  let frame = 0;
  let lastDraw = 0;
  let time = 0;

  function random(seed) {
    return () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return seed / 4294967296;
    };
  }

  function filledCircle(ctx, x, y, radius, fill) {
    ctx.beginPath();
    ctx.arc(x, y, radius, 0, circle);
    ctx.fillStyle = fill;
    ctx.fill();
  }

  function colorFade(ctx, x, y, radius, color) {
    const fade = ctx.createRadialGradient(x, y, 0, x, y, radius);
    fade.addColorStop(0, color);
    fade.addColorStop(1, 'transparent');
    filledCircle(ctx, x, y, radius, fade);
  }

  function sky(ctx, w, h, colors) {
    const fade = ctx.createLinearGradient(0, 0, 0, h);
    for (const [position, color] of colors) fade.addColorStop(position, color);
    ctx.fillStyle = fade;
    ctx.fillRect(0, 0, w, h);
  }

  function ridge(ctx, w, h, color, points) {
    ctx.beginPath();
    ctx.moveTo(0, points[0] * h);
    for (const [index, height] of points.entries()) {
      ctx.lineTo(index * w / (points.length - 1), height * h);
    }
    ctx.lineTo(w, h);
    ctx.lineTo(0, h);
    ctx.fillStyle = color;
    ctx.fill();
  }

  function space(ctx, w, h) {
    sky(ctx, w, h, [[0, '#080d21'], [.6, '#141832'], [1, '#070d20']]);
    colorFade(ctx, w * .73, h * .44, w * .56, '#61428f66');
    colorFade(ctx, w * .20, h * .82, w * .38, '#144f6866');
    const rand = random(730);
    const stars = Array.from({ length: 250 }, () => ({
      x: rand() * w, y: rand() * h, r: .35 + rand() * 1.2, phase: rand() * circle,
    }));
    for (const star of stars) filledCircle(ctx, star.x, star.y, star.r, '#e5eeff60');

    const x = w * .77;
    const y = h * .45;
    const r = Math.min(w * .125, h * .21);
    colorFade(ctx, x, y, r * 1.7, '#7972e261');
    const ring = (start, end) => {
      ctx.beginPath();
      ctx.ellipse(x, y + r * .12, r * 1.85, r * .31, -.27, start, end);
      ctx.strokeStyle = '#b7b1e570';
      ctx.lineWidth = r * .10;
      ctx.stroke();
      ctx.strokeStyle = '#c4b4f569';
      ctx.lineWidth = r * .026;
      ctx.stroke();
    };
    ring(Math.PI, circle);
    const planet = ctx.createRadialGradient(x - r * .42, y - r * .42, 0, x, y, r * 1.13);
    planet.addColorStop(0, '#c3bded');
    planet.addColorStop(.36, '#736eaf');
    planet.addColorStop(.76, '#352f62');
    planet.addColorStop(1, '#171933');
    filledCircle(ctx, x, y, r, planet);
    ring(0, Math.PI);

    return (out, seconds) => {
      for (const star of stars.slice(0, 39)) {
        out.globalAlpha = .12 + (.5 + .5 * Math.sin(seconds * 1.5 + star.phase)) * .68;
        filledCircle(out, star.x, star.y, star.r + .35, '#e6eaff');
      }
      out.globalAlpha = 1;
    };
  }

  function nature(ctx, w, h) {
    sky(ctx, w, h, [[0, '#142a40'], [.50, '#456971'], [.72, '#a67661'], [1, '#122d32']]);
    const sunX = w * .72;
    const sunY = h * .39;
    const sunR = Math.min(w * .060, h * .105);
    colorFade(ctx, sunX, sunY, sunR * 3.9, '#f9ba7c77');
    filledCircle(ctx, sunX, sunY, sunR, '#f9c18a');
    ridge(ctx, w, h, '#55777e', [.67,.54,.59,.43,.58,.48,.61,.51,.66,.58,.65]);
    ridge(ctx, w, h, '#34565e', [.66,.48,.54,.62,.57,.65,.56,.49,.62,.57,.67]);
    ridge(ctx, w, h, '#254c50', [.65,.60,.65,.68,.63,.68,.63,.59,.66,.62,.66]);
    const lake = ctx.createLinearGradient(0, h * .69, 0, h);
    lake.addColorStop(0, '#456f70');
    lake.addColorStop(1, '#0d2732');
    ctx.fillStyle = lake;
    ctx.fillRect(0, h * .68, w, h * .32);

    const rand = random(412);
    const ripples = Array.from({ length: 73 }, () => ({
      x: rand() * w, y: (.695 + rand() * .225) * h, width: 3 + rand() * w * .04, phase: rand() * circle,
    }));
    return (out, seconds) => {
      out.fillStyle = '#f7be905b';
      for (const line of ripples) {
        out.globalAlpha = .12 + .55 * (1 + Math.sin(seconds * 1.13 + line.phase)) / 2;
        out.fillRect(line.x + Math.sin(seconds * .5 + line.phase) * 8, line.y, line.width, 1.3);
      }
      out.globalAlpha = 1;
      shadeEdges(out, w, h);
    };
  }

  function city(ctx, w, h) {
    sky(ctx, w, h, [[0, '#14142c'], [.59, '#504365'], [.77, '#92596d'], [1, '#211b35']]);
    colorFade(ctx, w * .72, h * .55, h * .49, '#fa9b865c');
    const rand = random(208);
    const lights = [];
    for (const [layer, tone] of ['#313049', '#22263d', '#151c30'].entries()) {
      for (let x = -w * .02; x < w;) {
        const width = (.025 + rand() * .053) * w;
        const height = (.11 + rand() * .23) * h;
        const base = (.78 + layer * .06) * h;
        const top = base - height;
        ctx.fillStyle = tone;
        ctx.fillRect(x, top, width, h - top);
        if (rand() < .27) ctx.fillRect(x + width * .47, top - h * .025, 1.6, h * .025);
        const gap = Math.max(7, Math.min(18, width / 4.8));
        for (let row = top + 9; row < base - 10; row += gap) {
          for (let col = x + gap * .48; col < x + width - 4; col += gap) {
            if (rand() > .35) continue;
            ctx.fillStyle = rand() > .75 ? '#91caf58a' : '#ffbe7e82';
            ctx.fillRect(col, row, Math.max(2.1, gap * .31), Math.max(2, gap * .28));
            if (rand() < .06) lights.push([col, row, gap * .31, rand() * circle]);
          }
        }
        x += width + w * (.007 + rand() * .012);
      }
    }
    return (out, seconds) => {
      out.fillStyle = '#ffe1a7';
      for (const [x, y, width, phase] of lights) {
        out.globalAlpha = .12 + (1 + Math.sin(seconds * .85 + phase)) * .28;
        out.fillRect(x, y, width, 2.7);
      }
      out.globalAlpha = 1;
      for (let lane = 0; lane < 3; lane++) {
        const x = ((seconds * (37 + lane * 9) + lane * w / 3) % (w + 40)) - 20;
        const y = h * (.895 + lane * .017);
        colorFade(out, x, y, 11, lane === 1 ? '#ff657995' : '#ffd9aa95');
        out.fillStyle = lane === 1 ? '#f3919d' : '#ffe2c2';
        out.fillRect(x, y, 5, 1.5);
      }
      shadeEdges(out, w, h);
    };
  }

  function shadeEdges(ctx, w, h) {
    const shade = ctx.createLinearGradient(0, h * .73, 0, h);
    shade.addColorStop(0, 'transparent');
    shade.addColorStop(1, '#080d1bd4');
    ctx.fillStyle = shade;
    ctx.fillRect(0, h * .73, w, h * .27);
  }

  const scenes = new Map([['space', space], ['nature', nature], ['city', city]]);

  function paint() {
    context.drawImage(background, 0, 0);
    animate(context, time);
  }

  function tick(now) {
    frame = requestAnimationFrame(tick);
    if (now - lastDraw < 32) return;
    time += Math.min(now - lastDraw, 50) / 1000;
    lastDraw = now;
    paint();
  }

  function sync() {
    const name = home.dataset.wallpaper;
    const create = scenes.get(name);
    const visible = !home.hidden && !document.hidden && Boolean(create);
    if (!visible) {
      cancelAnimationFrame(frame);
      frame = 0;
      return;
    }
    const width = Math.round(home.clientWidth);
    const height = Math.round(home.clientHeight);
    if (!width || !height) return;
    const scale = Math.min(devicePixelRatio, 1.5, 1800 / width, 1120 / height);
    const w = Math.max(1, Math.round(width * scale));
    const h = Math.max(1, Math.round(height * scale));
    if (scene !== name || canvas.width !== w || canvas.height !== h) {
      canvas.width = background.width = w;
      canvas.height = background.height = h;
      scene = name;
      time = 0;
      animate = create(art, w, h);
      paint();
    }
    const moving = home.dataset.animateWallpaper !== 'false' && !reducedMotion.matches;
    if (!moving) {
      cancelAnimationFrame(frame);
      frame = 0;
    } else if (!frame) {
      lastDraw = performance.now();
      frame = requestAnimationFrame(tick);
    }
  }

  if (context && art) {
    new MutationObserver(sync).observe(home, { attributes: true, attributeFilter: ['hidden', 'data-wallpaper', 'data-animate-wallpaper'] });
    new ResizeObserver(sync).observe(home);
    document.addEventListener('visibilitychange', sync);
    reducedMotion.addEventListener('change', sync);
  }
})();
