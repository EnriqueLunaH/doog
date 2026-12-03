/* Deriva suaves formas de ruido, con la misma fase al cambiar de página. */
const hero = document.querySelector(".hero");

if (hero) {
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const canvas = document.createElement("canvas");
  const context = canvas.getContext("2d");

  if (context) {
    const theme = getComputedStyle(hero);
    const blue = theme.getPropertyValue("--hero-blue").trim();
    const yellow = theme.getPropertyValue("--hero-yellow").trim();
    const currents = [
      { color: blue, x: .78, y: .22, width: .57, height: .72, opacity: .58 },
      { color: yellow, x: .58, y: .81, width: .56, height: .62, opacity: .59 },
      { color: blue, x: .87, y: .79, width: .48, height: .62, opacity: .38 },
      { color: yellow, x: .38, y: .13, width: .38, height: .52, opacity: .24 },
    ];

    canvas.className = "hero-flow";
    canvas.setAttribute("aria-hidden", "true");
    canvas.hidden = true;
    hero.prepend(canvas);

    let visible = !("IntersectionObserver" in window);
    let frame = 0;
    let lastPaint = -Infinity;

    function sample(cell, channel) {
      let bits = cell ^ Math.imul(channel, 0x9e3779b9);
      bits = Math.imul(bits ^ (bits >>> 16), 0x21f0aaad);
      bits = Math.imul(bits ^ (bits >>> 15), 0x735a2d97);
      return ((bits ^ (bits >>> 15)) >>> 0) / 0x7fffffff - 1;
    }

    function drift(time, channel, period) {
      const position = time / period;
      const cell = Math.floor(position);
      const progress = position - cell;
      const eased = progress * progress * (3 - 2 * progress);
      const start = sample(cell, channel);
      return start + (sample(cell + 1, channel) - start) * eased;
    }

    function paint(time) {
      const seconds = (performance.timeOrigin + time) / 1000;
      context.clearRect(0, 0, canvas.width, canvas.height);
      context.save();
      context.scale(canvas.width, canvas.height);

      currents.forEach((current, index) => {
        const channel = index * 7 + 1;
        const x = current.x + .16 * drift(seconds, channel, 6.1);
        const y = current.y + .23 * drift(seconds, channel + 1, 5.7);
        const width = current.width * (1 + .22 * drift(seconds, channel + 2, 7.3));
        const height = current.height * (1 + .26 * drift(seconds, channel + 3, 6.7));

        context.save();
        context.translate(x, y);
        context.rotate(.7 * drift(seconds, channel + 4, 8.3));
        context.scale(width, height);
        context.globalAlpha = current.opacity * (1 + .16 * drift(seconds, channel + 5, 7.9));
        const glow = context.createRadialGradient(0, 0, 0, 0, 0, 1);
        glow.addColorStop(0, current.color);
        glow.addColorStop(.36, current.color + "c4");
        glow.addColorStop(.73, current.color + "36");
        glow.addColorStop(1, current.color + "00");
        context.fillStyle = glow;
        context.fillRect(-1, -1, 2, 2);
        context.restore();
      });

      context.restore();
    }

    function resize() {
      const longestSide = Math.max(hero.clientWidth, hero.clientHeight, 1);
      const scale = Math.min(1, 640 / longestSide);
      const width = Math.max(1, Math.round(hero.clientWidth * scale));
      const height = Math.max(1, Math.round(hero.clientHeight * scale));
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width;
        canvas.height = height;
      }
      lastPaint = -Infinity;
    }

    function animate(time) {
      if (time - lastPaint >= 32) {
        paint(time);
        lastPaint = time;
      }
      frame = requestAnimationFrame(animate);
    }

    function updateMotion() {
      if (motion.matches) {
        canvas.hidden = true;
        hero.classList.remove("has-hero-flow");
      }

      if (motion.matches || !visible || document.hidden) {
        if (frame) cancelAnimationFrame(frame);
        frame = 0;
        return;
      }
      if (!frame) {
        resize();
        paint(performance.now());
        canvas.hidden = false;
        hero.classList.add("has-hero-flow");
        frame = requestAnimationFrame(animate);
      }
    }

    if ("ResizeObserver" in window) {
      new ResizeObserver(resize).observe(hero);
    } else {
      window.addEventListener("resize", resize);
    }

    if ("IntersectionObserver" in window) {
      new IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting;
        updateMotion();
      }).observe(hero);
    }

    motion.addEventListener("change", updateMotion);
    document.addEventListener("visibilitychange", updateMotion);
    updateMotion();
  }
}
