'use strict';

const BoxGeometry = (() => {
  const sides = [
    { name: 'Front', axis: 1, across: 'width', down: 'height', neighbors: [2, 0, 2, 0] },
    { name: 'Back', axis: 1, across: 'width', down: 'height', neighbors: [2, 0, 2, 0] },
    { name: 'Left', axis: 0, across: 'depth', down: 'height', neighbors: [2, 1, 2, 1] },
    { name: 'Right', axis: 0, across: 'depth', down: 'height', neighbors: [2, 1, 2, 1] },
    { name: 'Bottom', axis: 2, across: 'width', down: 'depth', neighbors: [1, 0, 1, 0] },
    { name: 'Top', axis: 2, across: 'width', down: 'depth', neighbors: [1, 0, 1, 0] },
  ];

  function panelPoints(face, box, counts) {
    const { thickness, open } = box;
    const width = box[face.across];
    const height = box[face.down];
    const edges = [
      { x: 0, y: 0, dx: 1, dy: 0, length: width, count: counts[face.across] },
      { x: width, y: 0, dx: 0, dy: 1, length: height, count: counts[face.down] },
      { x: width, y: height, dx: -1, dy: 0, length: width, count: counts[face.across] },
      { x: 0, y: height, dx: 0, dy: -1, length: height, count: counts[face.down] },
    ];
    const points = [];
    const openEdge = index => open && face.axis !== 2 && index === 0;
    const ownsEnds = index => openEdge(index) || face.axis > face.neighbors[index];

    edges.forEach(({ x, y, dx, dy, length, count }, index) => {
      const point = (along, inset) => [x + dx * along - dy * inset, y + dy * along + dx * inset];
      const endpoint = ownsEnds(index) ? 0 : thickness;
      // A corner square belongs to the panel that owns both adjoining edge ends.
      const ownsStartCorner = endpoint === 0 && ownsEnds((index + 3) % 4);
      const ownsEndCorner = endpoint === 0 && ownsEnds((index + 1) % 4);
      points.push(point(ownsStartCorner ? 0 : thickness, endpoint));
      if (!openEdge(index)) {
        for (let cut = 1; cut < count; cut++) {
          const along = thickness + cut * (length - 2 * thickness) / count;
          const next = cut % 2 ? thickness - endpoint : endpoint;
          points.push(point(along, thickness - next), point(along, next));
        }
      }
      points.push(point(ownsEndCorner ? length : length - thickness, endpoint));
    });

    const distinct = points.filter(([x, y], index) => {
      const [previousX, previousY] = points[(index + points.length - 1) % points.length];
      return x !== previousX || y !== previousY;
    });
    return distinct.filter(([x, y], index) => {
      const [previousX, previousY] = distinct[(index + distinct.length - 1) % distinct.length];
      const [nextX, nextY] = distinct[(index + 1) % distinct.length];
      return !(previousX === x && nextX === x) && !(previousY === y && nextY === y);
    });
  }

  // Offset the clockwise outline by half the full cut width.
  function offset(points, distance) {
    return points.map(([x, y], index) => {
      const [previousX, previousY] = points[(index + points.length - 1) % points.length];
      const [nextX, nextY] = points[(index + 1) % points.length];
      return [
        x + distance * (Math.sign(y - previousY) + Math.sign(nextY - y)),
        y - distance * (Math.sign(x - previousX) + Math.sign(nextX - x)),
      ];
    });
  }

  function build(box) {
    const { width, depth, height, thickness, finger, kerf, open } = box;
    if (![width, depth, height, thickness, finger, kerf].every(Number.isFinite)) {
      throw new Error('Enter a number in every field.');
    }
    if (thickness < 0.1 || finger <= 0 || kerf < 0 || kerf >= thickness) {
      throw new Error('Use thickness of at least 0.1 mm, a positive finger width, and kerf smaller than the thickness.');
    }
    const counts = {};
    for (const dimension of ['width', 'depth', 'height']) {
      const length = box[dimension];
      const usable = length - 2 * thickness;
      const minimumFinger = Math.max(thickness, kerf * 2);
      if (usable < 3 * minimumFinger || length > 3000) {
        throw new Error('Each outside dimension must fit at least three fingers plus the two corners and be at most 3,000 mm.');
      }
      const limit = Math.min(201, Math.floor(usable / minimumFinger));
      const largestOdd = limit % 2 ? limit : limit - 1;
      counts[dimension] = Math.min(largestOdd, Math.max(3, 2 * Math.round((usable / finger - 1) / 2) + 1));
    }

    const gap = Math.max(4, thickness);
    const margin = 2;
    let y = margin;
    let layoutWidth = 0;
    const panels = [];
    const faces = open ? sides.slice(0, -1) : sides;
    for (let index = 0; index < faces.length; index += 2) {
      let x = margin;
      let rowHeight = 0;
      for (const face of faces.slice(index, index + 2)) {
        const across = box[face.across];
        const down = box[face.down];
        const points = offset(panelPoints(face, box, counts), kerf / 2)
          .map(([px, py]) => [px + x + kerf / 2, py + y + kerf / 2]);
        panels.push({ name: face.name, points, center: [x + (across + kerf) / 2, y + (down + kerf) / 2] });
        x += across + kerf + gap;
        rowHeight = Math.max(rowHeight, down + kerf);
      }
      layoutWidth = Math.max(layoutWidth, x - gap + margin);
      y += rowHeight + gap;
    }
    return { panels, width: layoutWidth, height: y - gap + margin };
  }

  const rounded = number => Number(number.toFixed(5));
  function svg(layout, preview = false) {
    const { panels, width, height } = layout;
    const paths = panels.map(panel => {
      const coordinates = panel.points.map(point => point.map(rounded).join(' '));
      return '<path d="M ' + coordinates.join(' L ') + ' Z"/>';
    }).join('\n');
    const labels = preview ? panels.map(({ name, center: [x, y] }) =>
      '<text x="' + x + '" y="' + y + '">' + name + '</text>').join('') : '';
    return '<svg xmlns="http://www.w3.org/2000/svg" width="' + rounded(width) + 'mm" height="' + rounded(height) +
      'mm" viewBox="0 0 ' + rounded(width) + ' ' + rounded(height) + '"' +
      (preview ? ' role="img" aria-label="Box panel cut layout"' : '') + '>\n' +
      '<g fill="none" stroke="#171717" stroke-width="' + (preview ? '1.4' : '0.1') + '"' +
      '>\n' + paths +
      '\n</g>\n' + (preview ? '<g fill="#333" text-anchor="middle" dominant-baseline="middle" font-size="' +
      Math.min(width / 28, height / 16) + '">' + labels + '</g>\n' : '') + '</svg>\n';
  }

  function dxf(layout) {
    const records = [
      0, 'SECTION', 2, 'HEADER',
      9, '$ACADVER', 1, 'AC1015',
      9, '$INSUNITS', 70, 4,
      9, '$MEASUREMENT', 70, 1,
      0, 'ENDSEC',
      0, 'SECTION', 2, 'ENTITIES',
    ];
    layout.panels.forEach(({ points }, index) => {
      records.push(
        0, 'LWPOLYLINE', 5, (index + 256).toString(16).toUpperCase(),
        100, 'AcDbEntity', 8, '0', 100, 'AcDbPolyline',
        90, points.length, 70, 1,
      );
      // DXF coordinates increase upwards, while the SVG layout increases downwards.
      for (const [x, y] of points) {
        records.push(10, rounded(x), 20, rounded(layout.height - y));
      }
    });
    records.push(0, 'ENDSEC', 0, 'EOF');
    return records.join('\r\n') + '\r\n';
  }

  return { build, svg, dxf };
})();

if (typeof module !== 'undefined') module.exports = BoxGeometry;
