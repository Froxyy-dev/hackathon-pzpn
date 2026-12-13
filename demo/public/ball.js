function drawBall() {
  const canvas = document.querySelector("canvas"),
    ctx = canvas.getContext("2d");
  const size = canvas.width,
    img = ctx.createImageData(size, size);
  const vertices = [],
    phi = (1 + Math.sqrt(5)) / 2;
  for (const i of [-1, 1])
    for (const j of [-phi, phi]) vertices.push([0, i, j], [j, 0, i], [i, j, 0]);
  let seed = 13;
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const u = (2 * x + 1) / size - 1,
        v = (2 * y + 1) / size - 1,
        z = Math.sqrt(1 - u * u - v * v);
      if (!z) continue;
      const X = 0.96 * u + 0.28 * z,
        Y = v * 0.8 - (z * 0.96 - u * 0.28) * 0.6,
        Z = v * 0.6 + (z * 0.96 - u * 0.28) * 0.8;
      let a = -3,
        b = -3,
        c = -3,
        d = -3;
      for (let i = 0; i < 12; i++) {
        const p = vertices[i],
          k = p[0] * X + p[1] * Y + p[2] * Z;
        if (k > a) {
          d = c;
          c = b;
          b = a;
          a = k;
        } else if (k > b) {
          d = c;
          c = b;
          b = k;
        } else if (k > c) {
          d = c;
          c = k;
        } else if (k > d) d = k;
      }
      const edge = a - (a + b + c) * 0.4472135955;
      const seam = edge > 0 ? edge : Math.min(-edge, (c - d) * 0.25);
      seed = (seed * 16807) % 2147483647;
      const light = Math.max(
        0,
        Math.min(
          1,
          0.46 +
            0.56 * z -
            0.4 * u -
            0.55 * v +
            (seed / 2147483647 - 0.5) * 0.11,
        ),
      );
      const white = edge < 0,
        shade = Math.min(1, 0.45 + seam * 100);
      const idx = 4 * (y * size + x);
      img.data[idx] = (white ? 174 + 81 * light : 105 + 121 * light) * shade;
      img.data[idx + 1] = (white ? 6 + 246 * light : 5 + 8 * light) * shade;
      img.data[idx + 2] = (white ? 35 + 219 * light : 25 + 10 * light) * shade;
      img.data[idx + 3] = 255;
    }
  ctx.putImageData(img, 0, 0);
}
