/* ============================================================
   LLM GPU Cost Optimizer — PHASE 13
   Lightweight 3D AI Infrastructure Background
   ------------------------------------------------------------
   Zero-dependency canvas (2D context) 3D projection engine.

   - Ambient neural network mesh
   - Central Smart Router "core" with rotating rings
   - SMALL / MEDIUM / LARGE model nodes + PROMPT + GPU + CACHE
   - Animated data particles flowing along real request paths
   - Router state driven ONLY by live frontend events
   - pointer-events: none — layer never blocks the UI
   - capped pixel ratio, pauses when tab is hidden
   - prefers-reduced-motion: single static frame, no loop
   ============================================================ */
(function () {
  'use strict';

  var canvas = document.getElementById('aiBgCanvas');
  if (!canvas) return;

  var ctx = canvas.getContext('2d');
  var reduceMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  var robotUrl = canvas.getAttribute('data-robot') || '/static/images/ai-robot.png';
  var robotImg = new Image();
  var robotReady = false;
  robotImg.onload = function () { robotReady = true; };
  robotImg.onerror = function () { robotReady = false; };
  robotImg.src = robotUrl;

  function noop() {}
  if (!ctx) {
    window.AIBg = { alive: false, setState: noop, selectModel: noop, burst: noop, reset: noop };
    return;
  }

  /* ------------------------------------------------------------------
     Configuration
     ------------------------------------------------------------------ */
  var MAX_DPR = 1.75;
  var FOV = 3.4;
  var W = 0;
  var H = 0;
  var DPR = 1;
  var cx = 0;
  var cy = 0;
  var unit = 0;
  var layoutScale = 1;
  var xSpread = 1;
  var isMobile = false;
  var isTablet = false;
  var stateName = 'idle';
  var targetModel = null;          /* 'small' | 'medium' | 'large' | null */
  var successPulse = 0;            /* decaying glow after a finished request */
  var running = false;
  var staticDrawn = false;

  /* ------------------------------------------------------------------
     Scene nodes (world coords: x right, y up, z depth)
     ------------------------------------------------------------------ */
  var NODES = [
    { id: 'prompt', label: 'PROMPT', sub: 'Your request', x: -1.08, y: 0.04, z: 0.15, type: 'prompt', color: '#7fcde0' },
    { id: 'router', label: 'SMART ROUTER', sub: 'Smart Router', x: 0.0, y: 0.0, z: 0.9, type: 'router', color: '#67c7dd' },
    { id: 'small', label: 'SMALL', sub: 'llama3.2:1b', x: 0.62, y: 0.72, z: 0.0, type: 'model', color: '#4fa8b8', model: 'small', tier: 'CHEAP', cap: '40' },
    { id: 'medium', label: 'MEDIUM', sub: 'llama3.2:3b', x: 0.95, y: 0.1, z: -0.12, type: 'model', color: '#5cb995', model: 'medium', tier: 'MEDIUM', cap: '70' },
    { id: 'large', label: 'LARGE', sub: 'deepseek-r1:7b', x: 0.62, y: -0.62, z: -0.24, type: 'model', color: '#d9a45c', model: 'large', tier: 'EXPENSIVE', cap: '95' },
    { id: 'gpu', label: 'GPU COMPUTE', sub: 'Local Ollama', x: 1.32, y: 0.02, z: 0.35, type: 'gpu', color: '#8fd0b0' },
    { id: 'cache', label: 'CACHE', sub: 'Reuse', x: -0.52, y: -0.88, z: 0.1, type: 'cache', color: '#e6b968' }
  ];

  var NODE_MAP = {};
  NODES.forEach(function (n) { NODE_MAP[n.id] = n; });

  /* ------------------------------------------------------------------
     Particle routes (quadratic bezier through a control point)
     ------------------------------------------------------------------ */
  function ctrl(a, b, pull) {
    return { x: (a.x + b.x) / 2 + pull.x, y: (a.y + b.y) / 2 + pull.y, z: (a.z + b.z) / 2 + pull.z };
  }

  var ROUTES = [
    { id: 'mainIn', a: NODE_MAP.prompt, b: NODE_MAP.router, pull: { x: -0.08, y: -0.4, z: 0.1 }, color: '#7fcde0', mode: 'in' },
    { id: 'routerSmall', a: NODE_MAP.router, b: NODE_MAP.small, pull: { x: -0.05, y: 0.42, z: -0.1 }, color: '#4fa8b8', mode: 'small' },
    { id: 'routerMedium', a: NODE_MAP.router, b: NODE_MAP.medium, pull: { x: 0.44, y: -0.05, z: -0.1 }, color: '#5cb995', mode: 'medium' },
    { id: 'routerLarge', a: NODE_MAP.router, b: NODE_MAP.large, pull: { x: 0.4, y: -0.44, z: -0.15 }, color: '#d9a45c', mode: 'large' },
    { id: 'routerGpu', a: NODE_MAP.router, b: NODE_MAP.gpu, pull: { x: 0.52, y: 0.24, z: 0.1 }, color: '#8fd0b0', mode: 'gpu' },
    { id: 'promptCache', a: NODE_MAP.prompt, b: NODE_MAP.cache, pull: { x: -0.35, y: -0.5, z: -0.1 }, color: '#e6b968', mode: 'cache' },
    { id: 'cacheRouter', a: NODE_MAP.cache, b: NODE_MAP.router, pull: { x: 0.1, y: 0.3, z: 0.1 }, color: '#e6b968', mode: 'cache' },
    { id: 'cacheGpu', a: NODE_MAP.cache, b: NODE_MAP.gpu, pull: { x: 0.35, y: -0.4, z: 0.15 }, color: '#e6b968', mode: 'cache' },
    { id: 'smallGpu', a: NODE_MAP.small, b: NODE_MAP.gpu, pull: { x: 0.7, y: 0.3, z: 0.05 }, color: '#9ad9ec', mode: 'compute' },
    { id: 'mediumGpu', a: NODE_MAP.medium, b: NODE_MAP.gpu, pull: { x: 0.85, y: 0.16, z: 0.05 }, color: '#9ad9ec', mode: 'compute' },
    { id: 'largeGpu', a: NODE_MAP.large, b: NODE_MAP.gpu, pull: { x: 0.5, y: -0.05, z: 0.15 }, color: '#9ad9ec', mode: 'compute' }
  ];

  ROUTES.forEach(function (r, i) {
    r.index = i;
    r.ctrl = ctrl(r.a, r.b, r.pull);
  });

  function pointOn(route, t) {
    var u = 1 - t;
    return {
      x: u * u * route.a.x + 2 * u * t * route.ctrl.x + t * t * route.b.x,
      y: u * u * route.a.y + 2 * u * t * route.ctrl.y + t * t * route.b.y,
      z: u * u * route.a.z + 2 * u * t * route.ctrl.z + t * t * route.b.z
    };
  }

  /* ------------------------------------------------------------------
     Ambient neural mesh (decorative background texture)
     ------------------------------------------------------------------ */
  var meshNodes = [];
  var meshLinks = [];

  function buildMesh() {
    meshNodes = [];
    meshLinks = [];
    var count = isMobile ? 18 : (isTablet ? 28 : 42);
    for (var i = 0; i < count; i++) {
      meshNodes.push({
        x: (Math.random() * 2 - 1) * 1.9,
        y: (Math.random() * 2 - 1) * 1.05,
        z: (Math.random() * 1.3 - 0.5),
        phase: Math.random() * Math.PI * 2,
        speed: 0.15 + Math.random() * 0.3,
        r: 1 + Math.random() * 1.4
      });
    }
    for (i = 0; i < meshNodes.length; i++) {
      for (var j = i + 1; j < meshNodes.length; j++) {
        var dx = meshNodes[i].x - meshNodes[j].x;
        var dy = meshNodes[i].y - meshNodes[j].y;
        var dz = meshNodes[i].z - meshNodes[j].z;
        if (dx * dx + dy * dy + dz * dz < 0.85) meshLinks.push([i, j]);
      }
    }
  }

  /* ------------------------------------------------------------------
     Projection
     ------------------------------------------------------------------ */
  function project(nx, ny, nz) {
    var s = FOV / (FOV + nz);
    return { x: cx + nx * xSpread * layoutScale * unit * s, y: cy - ny * layoutScale * unit * s, s: s };
  }

  function resize() {
    DPR = Math.min(window.devicePixelRatio || 1, MAX_DPR);
    W = window.innerWidth;
    H = window.innerHeight;
    canvas.width = Math.max(1, Math.floor(W * DPR));
    canvas.height = Math.max(1, Math.floor(H * DPR));
    canvas.style.width = W + 'px';
    canvas.style.height = H + 'px';
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);

    isMobile = W < 720;
    isTablet = !isMobile && W < 1100;
    layoutScale = isMobile ? 0.6 : (isTablet ? 0.8 : 1);
    xSpread = Math.max(0.5, Math.min(1.35, (W / H) * 0.62));
    unit = Math.min(W, H) * 0.42;
    cx = W * 0.5 + (W < 1100 ? 0 : 78);
    cy = H * 0.5 + 8;
    buildMesh();
  }

  /* ------------------------------------------------------------------
     Flow particles
     ------------------------------------------------------------------ */
  var particles = [];

  function spawnParticle(routeIndex, boost) {
    particles.push({
      route: routeIndex,
      t: 0,
      speed: (0.011 + Math.random() * 0.012) * (boost || 1),
      size: 1.6 + Math.random() * 1.6,
      pulse: Math.random() * Math.PI * 2
    });
    var cap = isMobile ? 14 : (isTablet ? 26 : 46);
    if (particles.length > cap) particles.shift();
  }

  /* Route weights depend on live state + selected model. */
  function routeWeight(route, clock) {
    var mode = route.mode;
    var sel = targetModel;
    var w = 0;
    if (stateName === 'idle') {
      if (mode === 'in') w = 1;
      else if (mode === 'gpu') w = 0.8;
      else if (mode === 'small' || mode === 'medium' || mode === 'large') w = 0.5;
      else w = 0.15;
    } else if (stateName === 'analyzing') {
      if (mode === 'in') w = 4;
      else w = 0.3;
    } else if (stateName === 'routing') {
      if (mode === 'in') w = 3.2;
      else if (mode === 'small' || mode === 'medium' || mode === 'large') {
        w = 1 + Math.sin(clock * 6 + route.index * 2.1) * 0.8;
      } else w = 0.25;
    } else if (stateName === 'generating') {
      if (sel && mode === sel) w = 6;
      else if (sel && mode === 'in') w = 3;
      else if (sel && mode === 'compute') w = 3;
      else if (mode === 'in' || mode === 'small' || mode === 'medium' || mode === 'large') w = 0.18;
      else w = 0.4;
    } else if (stateName === 'success' || stateName === 'cache-hit') {
      if (mode === 'cache' && stateName === 'cache-hit') w = 3.4;
      else if (mode === 'in') w = 0.8;
      else if (sel && mode === sel) w = stateName === 'success' ? 4.5 : 1.5;
      else if (sel && mode === 'compute' && stateName === 'success') w = 2.6;
      else w = 0.12;
    } else if (stateName === 'error') {
      if (mode === 'in') w = 1.2;
      else w = 0.06;
    }
    return Math.max(0, w);
  }

  function pickWeightedRoute(clock) {
    var total = 0;
    var weights = ROUTES.map(function (r) { var wt = routeWeight(r, clock); total += wt; return wt; });
    if (total <= 0) return ROUTES[0];
    var roll = Math.random() * total;
    for (var i = 0; i < weights.length; i++) {
      roll -= weights[i];
      if (roll <= 0) return ROUTES[i];
    }
    return ROUTES[ROUTES.length - 1];
  }

  /* ------------------------------------------------------------------
     Drawing helpers
     ------------------------------------------------------------------ */
  function rgba(hex, a) {
    var r = parseInt(hex.slice(1, 3), 16);
    var g = parseInt(hex.slice(3, 5), 16);
    var b = parseInt(hex.slice(5, 7), 16);
    return 'rgba(' + r + ',' + g + ',' + b + ',' + a + ')';
  }

  function drawGlow(x, y, r, color, alpha) {
    var g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, rgba(color, alpha));
    g.addColorStop(1, rgba(color, 0));
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }

  function drawLabel(x, y, lines, color, alpha, size) {
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = '700 ' + (size || 10.5) + 'px "Space Grotesk", "DM Sans", sans-serif';
    ctx.fillStyle = rgba(color, alpha);
    for (var i = 0; i < lines.length; i++) {
      ctx.fillText(lines[i], x, y + i * (size ? size + 4 : 15));
    }
  }

  var statePalette = {
    idle:      { color: '#67c7dd', ringSpeed: 0.25, glow: 0.75, label: 'Smart Router' },
    analyzing: { color: '#67c7dd', ringSpeed: 0.8,  glow: 1.05, label: 'Analyzing Request' },
    routing:   { color: '#5cb995', ringSpeed: 1.4,  glow: 1.25, label: 'Selecting Best Model' },
    generating:{ color: '#5cb995', ringSpeed: 2.0,  glow: 1.45, label: 'Generating Response' },
    success:   { color: '#73e2b2', ringSpeed: 1.15, glow: 1.55, label: 'Optimized' },
    'cache-hit':{ color: '#f4b860', ringSpeed: 1.5, glow: 1.6,  label: 'Cache Hit' },
    error:     { color: '#cf6a58', ringSpeed: 0.5,  glow: 1.2,  label: 'Attention Required' }
  };

  function drawRouterCore(pos, clock) {
    var pal = statePalette[stateName] || statePalette.idle;
    var base = pos.s;
    var x = pos.x;
    var y = pos.y;
    var shake = 0;
    if (stateName === 'error') shake = Math.sin(clock * 32) * 2.4;

    drawGlow(x + shake, y, (96 + successPulse * 40) * base, pal.color, 0.22 * pal.glow);
    drawGlow(x + shake, y, 44 * base, pal.color, 0.3 * pal.glow);

    /* three rotating dashed rings */
    for (var i = 0; i < 3; i++) {
      var rr = (24 + i * 10) * base;
      var speed = pal.ringSpeed * (i % 2 === 0 ? 1 : -1.4);
      ctx.save();
      ctx.translate(x + shake, y);
      ctx.rotate(clock * speed * (i + 1) * 0.8);
      ctx.strokeStyle = rgba(pal.color, 0.5 - i * 0.12);
      ctx.lineWidth = 1.1;
      ctx.setLineDash([5, 7]);
      ctx.lineDashOffset = -clock * (12 + i * 8);
      ctx.beginPath();
      ctx.arc(0, 0, rr, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }

    /* glass core */
    var g = ctx.createRadialGradient(x - 6 * base, y - 6 * base, 2, x, y, 13 * base + 1);
    g.addColorStop(0, 'rgba(255,255,255,0.96)');
    g.addColorStop(0.3, rgba(pal.color, 0.85));
    g.addColorStop(1, rgba(pal.color, 0.25));
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(x + shake, y, 13 * base, 0, Math.PI * 2);
    ctx.fill();

    /* orbiting satellites */
    for (i = 0; i < 3; i++) {
      var oa = clock * (0.9 + i * 0.35) + i * 2.1;
      drawGlow(x + Math.cos(oa) * 31 * base, y + Math.sin(oa) * 17 * base, 3.4 * base, '#ffffff', 0.55);
    }

    /* state label beneath the core */
    var lx = x + shake;
    var ly = y + 34 * base;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = '700 12px "Space Grotesk", "DM Sans", sans-serif';
    ctx.fillStyle = rgba('#ffffff', 0.95);
    ctx.shadowColor = rgba(pal.color, 0.85);
    ctx.shadowBlur = 10;
    ctx.fillText('SMART ROUTER', lx, ly);
    ctx.shadowBlur = 0;
    ctx.font = '600 10.5px "DM Sans", sans-serif';
    ctx.fillStyle = rgba(pal.color, 0.95);
    ctx.fillText(pal.label, lx, ly + 14);
  }

  function drawPromptNode(pos) {
    var x = pos.x;
    var y = pos.y;
    drawGlow(x, y, 26 * pos.s, '#7fcde0', 0.25);
    ctx.fillStyle = 'rgba(255,255,255,0.85)';
    ctx.strokeStyle = 'rgba(103,199,221,0.7)';
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x - 11 * pos.s, y - 8 * pos.s, 22 * pos.s, 16 * pos.s, 5 * pos.s);
    else ctx.rect(x - 11 * pos.s, y - 8 * pos.s, 22 * pos.s, 16 * pos.s);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = 'rgba(46,120,140,0.85)';
    for (var i = 0; i < 2; i++) {
      ctx.beginPath();
      ctx.arc(x - 5 * pos.s + i * 7 * pos.s, y, 1.3 * pos.s, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  function drawCacheNode(pos) {
    var x = pos.x;
    var y = pos.y;
    var active = stateName === 'cache-hit';
    drawGlow(x, y, (active ? 36 : 22) * pos.s, '#e6b968', active ? 0.5 : 0.22);
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(Math.PI / 4);
    var r = 7 * pos.s;
    ctx.fillStyle = rgba('#e6b968', 0.5);
    ctx.strokeStyle = 'rgba(255,255,255,0.7)';
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.rect(-r, -r, r * 2, r * 2);
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  function drawGpuNode(pos) {
    var x = pos.x;
    var y = pos.y;
    drawGlow(x, y, 28 * pos.s, '#8fd0b0', 0.24);
    var s = 9 * pos.s;
    ctx.fillStyle = 'rgba(78,156,130,0.28)';
    ctx.strokeStyle = 'rgba(143,208,176,0.8)';
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x - s, y - s, s * 2, s * 2, 3 * pos.s);
    else ctx.rect(x - s, y - s, s * 2, s * 2);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = 'rgba(235,255,246,0.9)';
    for (var i = -1; i <= 1; i++) {
      ctx.beginPath();
      ctx.arc(x + i * 4.4 * pos.s, y, 0.9 * pos.s, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.strokeStyle = 'rgba(255,255,255,0.5)';
    ctx.lineWidth = 1;
    for (i = 0; i < 3; i++) {
      ctx.beginPath();
      ctx.moveTo(x - s + i * 3.5 * pos.s, y - s);
      ctx.lineTo(x - s + i * 3.5 * pos.s, y - s - 2.4 * pos.s);
      ctx.stroke();
    }
  }

  function drawModelNode(node, pos, clock) {
    var color = node.color;
    var isTarget = targetModel === node.model;
    var dim = targetModel && !isTarget && (stateName === 'generating' || stateName === 'success' || stateName === 'routing');
    var base = dim ? 0.4 : 1;
    var r = isTarget ? 7.5 : 6.2;
    var glowR = (isTarget ? 34 : 22) * pos.s + successPulse * (isTarget ? 26 : 0);
    drawGlow(pos.x, pos.y, glowR, color, (isTarget ? 0.5 : 0.22) * base);
    var g = ctx.createRadialGradient(pos.x - r * 0.3 * pos.s, pos.y - r * 0.3 * pos.s, 0.5, pos.x, pos.y, r * pos.s);
    g.addColorStop(0, '#ffffff');
    g.addColorStop(0.35, rgba(color, 0.95));
    g.addColorStop(1, rgba(color, 1));
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(pos.x, pos.y, r * pos.s, 0, Math.PI * 2);
    ctx.fill();
    if (isTarget) {
      ctx.strokeStyle = rgba('#ffffff', 0.85);
      ctx.lineWidth = 1.4;
      ctx.setLineDash([4, 4]);
      ctx.lineDashOffset = -clock * 22;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, (r + 5.5) * pos.s, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    var sa = clock * (isTarget ? 2.4 : 1);
    drawGlow(pos.x + Math.cos(sa) * (r + 8) * pos.s,
             pos.y + Math.sin(sa * 0.8) * (r + 6) * pos.s,
             3 * pos.s, color, 0.35 * base);
    /* name + short hint only when there is room */
    if (base > 0.55 && !isMobile) {
      drawLabel(pos.x, pos.y + (r + 14) * pos.s, [node.label, node.sub + ' · Cap ' + node.cap], color, isTarget ? 0.85 : 0.5, isTarget ? 10.5 : 9);
    }
  }

  /* ------------------------------------------------------------------
     Infrastructure rings (floor-style circles beneath the scene)
     ------------------------------------------------------------------ */
  function drawRings(clock) {
    var rx = cx + 0.25 * unit * xSpread * layoutScale;
    var ry = cy + 0.72 * unit * layoutScale;
    var widths = [150, 205, 262];
    for (var i = 0; i < widths.length; i++) {
      ctx.save();
      ctx.translate(rx, ry);
      ctx.rotate(-0.06);
      ctx.beginPath();
      ctx.ellipse(0, 0, widths[i], widths[i] * 0.34, 0, 0, Math.PI * 2);
      ctx.strokeStyle = 'rgba(103,199,221,' + (0.14 - i * 0.03) + ')';
      ctx.lineWidth = 1;
      ctx.setLineDash([2, 6]);
      ctx.lineDashOffset = -clock * (6 + i * 4);
      ctx.stroke();
      ctx.restore();
    }
  }

  /* ------------------------------------------------------------------
     Main scene drawing
     ------------------------------------------------------------------ */

  /* Per-route screen positions (recomputed each frame because the
     camera sways slightly). */
  function drawConnections(clock) {
    var sway = stateName === 'error' ? Math.sin(clock * 30) * 1.6 : 0;
    ctx.lineWidth = 1;
    ROUTES.forEach(function (route) {
      var weight = routeWeight(route, clock);
      var a = project(route.a.x, route.a.y, route.a.z);
      var b = project(route.b.x, route.b.y, route.b.z);
      var c = project(route.ctrl.x, route.ctrl.y, route.ctrl.z);

      /* static link brightness grows with particle interest */
      var active = weight > 2.5;
      var baseA = active ? 0.32 : 0.14;
      if (stateName === 'idle') baseA = 0.1;
      if (stateName === 'error') baseA = 0.08;

      ctx.strokeStyle = rgba(route.color, baseA);
      ctx.beginPath();
      ctx.moveTo(a.x + sway, a.y);
      ctx.quadraticCurveTo(c.x + sway, c.y, b.x + sway, b.y);
      ctx.stroke();

      /* ghost pulses along very active links */
      if (active && weight > 3.5) {
        var gp = (clock * 0.28 + route.index * 0.17) % 1;
        var p = pointOn(route, gp);
        var pp = project(p.x, p.y, p.z);
        drawGlow(pp.x, pp.y, 4.2, route.color, 0.5);
      }
    });
  }

  function drawMesh(clock) {
    if (isMobile) return;
    ctx.lineWidth = 1;
    for (var i = 0; i < meshLinks.length; i++) {
      var a = meshNodes[meshLinks[i][0]];
      var b = meshNodes[meshLinks[i][1]];
      var ax = a.x + Math.sin(clock * a.speed + a.phase) * 0.06;
      var ay = a.y + Math.cos(clock * a.speed * 0.8 + a.phase) * 0.06;
      var bx = b.x + Math.sin(clock * b.speed + b.phase) * 0.06;
      var by = b.y + Math.cos(clock * b.speed * 0.8 + b.phase) * 0.06;
      var pa = project(ax, ay, a.z);
      var pb = project(bx, by, b.z);
      ctx.strokeStyle = 'rgba(109,165,178,0.06)';
      ctx.beginPath();
      ctx.moveTo(pa.x, pa.y);
      ctx.lineTo(pb.x, pb.y);
      ctx.stroke();
    }
    for (i = 0; i < meshNodes.length; i++) {
      var n = meshNodes[i];
      var nx = n.x + Math.sin(clock * n.speed + n.phase) * 0.06;
      var ny = n.y + Math.cos(clock * n.speed * 0.8 + n.phase) * 0.06;
      var p = project(nx, ny, n.z);
      drawGlow(p.x, p.y, 2.6 * p.s * n.r, '#8fc6d4', 0.1);
    }
  }

  function drawParticles(i) {
    var p = particles[i];
    var route = ROUTES[p.route];
    var t0 = p.t % 1;
    var pos = pointOn(route, t0);
    var sp = project(pos.x, pos.y, pos.z);
    var tail = pointOn(route, Math.max(0, p.t - 0.12));
    var tp = project(tail.x, tail.y, tail.z);
    var col = route.color;

    ctx.strokeStyle = rgba(col, 0.3);
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(tp.x, tp.y);
    ctx.quadraticCurveTo((tp.x + sp.x) / 2, (tp.y + sp.y) / 2, sp.x, sp.y);
    ctx.stroke();

    var glow = p.size * 3.2 * sp.s;
    drawGlow(sp.x, sp.y, glow, col, 0.28);
    ctx.fillStyle = rgba(col, 0.95);
    ctx.beginPath();
    ctx.arc(sp.x, sp.y, p.size * 0.8 * sp.s, 0, Math.PI * 2);
    ctx.fill();
    void p.pulse;
  }

  function drawRobot(clock) {
    if (!robotReady) return;
    var bob = Math.sin(clock * 1.1) * 7;
    var target = project(0.02, 0.78, 0.55);
    var w = (isMobile ? 58 : 84) * layoutScale * target.s;
    var h = w * (636 / 565);
    ctx.save();
    ctx.globalAlpha = 0.94;
    ctx.translate(target.x, target.y + bob - h * 0.35);
    ctx.drawImage(robotImg, -w / 2, -h / 2, w, h);
    ctx.restore();
  }

  function render(clock) {
    ctx.clearRect(0, 0, W, H);

    drawRings(clock);
    drawMesh(clock);
    drawConnections(clock);
    drawRobot(clock);

    /* particles */
    for (var i = 0; i < particles.length; i++) drawParticles(i);
    ctx.setLineDash([]);

    /* nodes (gpu/cache/prompt first, then models, router on top) */
    var pTimeout = project(NODE_MAP.prompt.x, NODE_MAP.prompt.y, NODE_MAP.prompt.z);
    drawPromptNode(pTimeout);
    var pCache = project(NODE_MAP.cache.x, NODE_MAP.cache.y, NODE_MAP.cache.z);
    drawCacheNode(pCache);
    var pGpu = project(NODE_MAP.gpu.x, NODE_MAP.gpu.y, NODE_MAP.gpu.z);
    drawGpuNode(pGpu);

    ['small', 'medium', 'large'].forEach(function (key) {
      var node = NODE_MAP[key];
      drawModelNode(node, project(node.x, node.y, node.z), clock);
    });

    var pRouter = project(NODE_MAP.router.x, NODE_MAP.router.y, NODE_MAP.router.z);
    drawRouterCore(pRouter, clock);
  }

  /* ------------------------------------------------------------------
     Animation loop (pauses when the tab is hidden; skipped entirely
     when prefers-reduced-motion is active).
     ------------------------------------------------------------------ */
  var rafId = null;
  var last = 0;
  var clock = 0;
  var hidden = false;

  function frame(now) {
    if (running && !hidden) {
      var dt = Math.min(64, now - last);
      last = now;
      clock += dt / 1000;
      stateTime += dt / 1000;
      if (successPulse > 0) successPulse = Math.max(0, successPulse - dt / 1600);

      /* spawn a small number of particles each frame */
      var targetActive = stateName === 'analyzing' || stateName === 'routing' || stateName === 'generating';
      var spawnRate = targetActive ? 1.8 : 0.6;
      var rnd = Math.random();
      if (rnd < spawnRate) spawnParticle(pickWeightedRoute(clock).index, targetActive ? 1.6 : 1);

      var i = 0;
      while (i < particles.length) {
        particles[i].t += particles[i].speed;
        if (particles[i].t >= 1) {
          if (stateName === 'generating' || stateName === 'success' || stateName === 'cache-hit' || stateName === 'routing') {
            /* recycle on completion to keep the flow continuous */
            particles[i].t = 0;
            particles[i].speed = 0.011 + Math.random() * 0.012;
            particles[i].route = pickWeightedRoute(clock).index;
          } else {
            particles.splice(i, 1);
            continue;
          }
        }
        i++;
      }

      render(clock);
      rafId = requestAnimationFrame(frame);
    }
  }

  function start() {
    if (running) return;
    running = true;
    last = performance.now();
    particles = [];
    for (var i = 0; i < (isMobile ? 10 : 22); i++) spawnParticle(ROUTES[Math.floor(Math.random() * 5)].index, 1);
    render(clock);
    rafId = requestAnimationFrame(frame);
  }

  function stop() {
    running = false;
    if (rafId) { cancelAnimationFrame(rafId); rafId = null; }
  }

  /* ------------------------------------------------------------------
     Public API (driven exclusively by real frontend state)
     ------------------------------------------------------------------ */
  window.AIBg = {
    alive: true,
    reducedMotion: reduceMotion,

    setState: function (name) {
      if (name === stateName) return;
      stateName = statePalette[name] ? name : 'idle';
      if (stateName === 'success') successPulse = 1;
      if (reducedMotion && !staticDrawn) { drawStatic(); }
    },

    selectModel: function (name) {
      targetModel = (name === 'small' || name === 'medium' || name === 'large') ? name : null;
      if (reducedMotion && !staticDrawn) { drawStatic(); }
    },

    /* extra particle activity when a request is submitted */
    burst: function () {
      var n = isMobile ? 8 : 22;
      for (var i = 0; i < n; i++) {
        spawnParticle(pickWeightedRoute(clock).index, 2.2);
      }
      if (reducedMotion && !staticDrawn) { drawStatic(); }
    },

    reset: function () {
      stateName = 'idle';
      targetModel = null;
      successPulse = 0;
    },

    dispose: stop
  };

  function drawStatic() {
    if (!ctx || staticDrawn) return;
    staticDrawn = true;
    resize();
    clock = 1.2;
    particles = [];
    for (var i = 0; i < 16; i++) spawnParticle(ROUTES[Math.floor(Math.random() * 5)].index, 1);
    render(clock);
  }

  /* ------------------------------------------------------------------
     Boot
     ------------------------------------------------------------------ */
  resize();

  document.addEventListener('visibilitychange', function () {
    hidden = document.hidden;
    if (hidden) stop();
    else if (running) { last = performance.now(); rafId = requestAnimationFrame(frame); }
  });

  window.addEventListener('resize', resize, { passive: true });
  window.addEventListener('orientationchange', resize, { passive: true });

  if (reduceMotion) {
    drawStatic();
  } else {
    start();
  }

  try {
    window.dispatchEvent(new CustomEvent('aibg:ready', { detail: { aiBg: window.AIBg } }));
  } catch (e) { /* older browsers */ }

})();