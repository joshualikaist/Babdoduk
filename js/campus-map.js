import * as THREE from './vendor/three-0.186.1/three.module.js';
import { GLTFLoader } from './vendor/three-0.186.1/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from './vendor/three-0.186.1/addons/loaders/DRACOLoader.js';
import { OrbitControls } from './vendor/three-0.186.1/addons/controls/OrbitControls.js';
import { place } from './campus-place.js?v=081fd5ad54';

export { place };

const PIN_LIFT = 14;
const reduceMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function webgl() {
  try {
    const c = document.createElement('canvas');
    return !!(window.WebGL2RenderingContext && c.getContext('webgl2'));
  } catch (e) {
    return false;
  }
}

function srgb(rgb) {
  return new THREE.Color().setRGB(rgb[0], rgb[1], rgb[2], THREE.SRGBColorSpace);
}

function hm(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return '';
  const kst = new Date(d.getTime() + 9 * 3600 * 1000);
  return String(kst.getUTCHours()).padStart(2, '0') + ':' + String(kst.getUTCMinutes()).padStart(2, '0');
}

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);
}

function buildingMaterial(palette) {
  const mat = new THREE.MeshLambertMaterial({ color: 0xffffff });
  const uniforms = {
    uWall: { value: srgb(palette.wall) }, uRoof: { value: srgb(palette.roof) }, uGlass: { value: srgb(palette.glass) },
    uHi: { value: srgb(palette.highlight) }, uPick: { value: srgb([0.93, 0.28, 0.55]) },
    uGlassStrong: { value: srgb(palette.glass_strong || palette.glass) },
    uBrickWall: { value: srgb(palette.brick_wall || palette.wall) }, uBrickRoof: { value: srgb(palette.brick_roof || palette.roof) },
    uMetalWall: { value: srgb(palette.metal_wall || palette.wall) }, uMetalRoof: { value: srgb(palette.metal_roof || palette.roof) },
    uIds: { value: new Float32Array(16) }, uSel: { value: 0 },
  };
  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float _bid;\nattribute float _style;\nvarying float vBid;\nvarying float vStyle;\nvarying vec3 vWorld;\nvarying vec3 vNormalW;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvBid = _bid;\nvStyle = _style;\nvWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;\nvNormalW = normalize(mat3(modelMatrix) * objectNormal);');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
uniform vec3 uWall; uniform vec3 uRoof; uniform vec3 uGlass; uniform vec3 uHi; uniform vec3 uPick;
uniform vec3 uGlassStrong; uniform vec3 uBrickWall; uniform vec3 uBrickRoof; uniform vec3 uMetalWall; uniform vec3 uMetalRoof;
uniform float uIds[16]; uniform float uSel;
varying float vBid; varying float vStyle; varying vec3 vWorld; varying vec3 vNormalW;`)
      .replace('vec4 diffuseColor = vec4( diffuse, opacity );', `
float ny = abs(vNormalW.y);
float roof = step(0.8, ny);
float wall = 1.0 - step(0.35, ny);
// Landmark styles (buildings-extra.json): 1 glass curtain, 2 red brick with a brown roof, 3 metal.
float glassy = step(0.5, vStyle) * (1.0 - step(1.5, vStyle));
float brick = step(1.5, vStyle) * (1.0 - step(2.5, vStyle));
float metal = step(2.5, vStyle);
float band = fract((vWorld.y - 0.4) / 3.6);
float along = vWorld.x - vWorld.z;
float lo = 0.38 - 0.24 * glassy + 0.04 * brick - 0.18 * metal;
float hi = 0.78 + 0.12 * glassy - 0.04 * brick + 0.07 * metal;
float mull = 0.22 - 0.14 * glassy + 0.08 * brick - 0.12 * metal;
float win = wall * step(lo, band) * (1.0 - step(hi, band)) * step(mull, fract(along / 3.2)) * step(2.2, vWorld.y);
float hot = 0.0;
for (int i = 0; i < 16; i++) { if (uIds[i] > 0.5 && abs(uIds[i] - vBid) < 0.5) hot = 1.0; }
float sel = (uSel > 0.5 && abs(uSel - vBid) < 0.5) ? 1.0 : 0.0;
vec3 wallC = mix(mix(uWall, uBrickWall, brick), uMetalWall, metal);
vec3 roofC = mix(mix(uRoof, uBrickRoof, brick), uMetalRoof, metal);
vec3 glassC = mix(uGlass, uGlassStrong, max(glassy, metal));
vec3 base = mix(wallC, roofC, roof);
base = mix(base, uHi, hot * 0.85);
base = mix(base, uPick, sel * 0.55);
// Windows smaller than a pixel would shimmer: they fade into the wall's average tone.
float px = length(fwidth(vWorld));
float fine = 1.0 - smoothstep(0.35, 0.9, px);
base = mix(base, glassC, mix(wall * (0.18 + 0.3 * glassy), win, fine) * (1.0 - sel * 0.6));
base *= mix(0.84, 1.0, smoothstep(0.4, 6.0, vWorld.y));
vec4 diffuseColor = vec4( base, opacity );`);
  };
  mat.userData.uniforms = uniforms;
  return mat;
}

// Schematic landmarks traced by hand from university guides linked in docs/GUIDE.md.
// Coordinates describe the illustration, not geographic boundaries or a routing network.
const seoulMaps = {
  snu: {
    points: [
      ["63", 230, 29],
      ["109", 97, 91],
      ["75-1", 376, -68],
      ["301", 88, -275],
      ["302", 90, -307],
      ["220", -8, 187],
      ["62", 128, 37],
      ["60", 192, 59],
      ["73", 203, 112],
      ["72", 130, 121],
      ["103", 259, 133],
      ["101", 265, 169],
      ["16", 208, 173],
      ["70", 119, 201],
      ["1", 108, 68],
      ["10", -101, 64],
      ["58", 70, 225],
      ["71", -19, 277],
      ["71-2", 105, 309],
      ["65", -6, -18],
      ["200", 336, -21],
      ["129", 6, -69],
      ["35", 141, -52],
      ["22", 205, -3],
      ["85", -401, 279],
      ["80", -445, 239],
      ["83", 159, 174],
      ["52", 50, 174],
      ["49", -8, 158],
      ["900", -210, 81],
    ],
    edge: [[37, -365], [316, -358], [279, -242], [478, 21], [410, 170], [525, 321], [83, 365], [-121, 297], [-250, 193], [-179, 331], [-525, 332], [-516, 224], [-323, 102], [-185, 45], [-90, -120], [77, -171]],
    roads: [
      [[418, 311], [354, 231], [336, 152], [341, 46], [307, -50], [261, -149], [190, -349]],
      [[332, 64], [176, 70], [8, 87], [-125, 82], [-307, 145], [-372, 234], [-276, 295]],
      [[205, -99], [21, 21], [65, 96], [203, 151], [316, 165]],
      [[-145, 282], [154, 234], [347, 230]],
      [[-52, 60], [-92, 177], [88, 193], [248, 215]],
      [[-32, 271], [46, 251], [261, 266], [407, 305]],
    ],
    fields: [[274, 216, 46, 35]]
  },
  yonsei: {
    points: [
      ["207", 9, 103],
      ["201", 40, 184],
      ["211", 6, 46],
      ["212", -19, 11],
      ["301", -119, 100],
      ["302", -189, 88],
      ["310", -114, 53],
      ["501", -104, -51],
      ["513", -122, -150],
      ["526", -225, -56],
      ["121", -94, 226],
      ["102", -114, 293],
      ["606", 209, -118],
      ["604", 299, -78],
      ["621", 307, -43],
      ["622", 332, -11],
      ["G1", 14, 291],
      ["G2", -299, 271],
      ["G3", -397, 155],
      ["G4", -307, -251],
      ["G5", 440, -115],
    ],
    edge: [[-420, -348], [-273, -365], [-73, -219], [35, -140], [474, -142], [525, 21], [363, 231], [119, 330], [-89, 365], [-525, 303], [-433, 145], [-335, 95], [-255, -120], [-350, -212]],
    roads: [
      [[9, 335], [-81, 14], [-148, -108], [-343, -271]],
      [[-407, 157], [-209, 160], [9, 142], [191, 127], [445, -113]],
      [[-225, -108], [-81, 14], [107, -1], [279, 31]],
      [[-71, 53], [-253, 56], [-325, 150], [-335, 246]],
      [[-276, 308], [-178, 241], [-24, 244], [173, 261]],
      [[-24, -31], [63, -108], [273, -100], [394, -21]],
    ],
    fields: [[-320, 236, 55, 30], [45, -21, 48, 22]]
  },
  korea: {
    points: [
      ["A1", 162, 277],
      ["A2", -218, 234],
      ["A3", 187, 218],
      ["A4", 280, 214],
      ["A5", 356, 195],
      ["A6", 298, 119],
      ["A7", 331, 78],
      ["A8", 374, 54],
      ["A9", 433, 152],
      ["A10", 492, 190],
      ["A11", 164, 154],
      ["A12", 103, 123],
      ["A13", 55, 209],
      ["A14", 293, 283],
      ["A15", -15, -264],
      ["A16", 75, -299],
      ["A17", 29, -156],
      ["A18", -83, 36],
      ["A19", -309, 181],
      ["A20", -283, 112],
      ["A21", -275, 42],
      ["A22", -429, 129],
      ["A23", -380, 268],
      ["A24", -446, 186],
      ["A25", -225, 133],
      ["A26", -376, 223],
      ["A27", 147, 68],
    ],
    edge: [[-525, 216], [-327, -11], [-241, 27], [-147, -96], [-103, -305], [169, -365], [331, -8], [525, 28], [521, 213], [247, 324], [38, 359], [-91, 225], [-250, 365], [-509, 296]],
    roads: [
      [[-537, 130], [-221, -14], [-68, 208], [1, 319]],
      [[-88, 199], [97, 80], [237, 56], [514, 93]],
      [[311, 308], [244, 194], [277, 24]],
      [[180, 240], [105, 181], [208, 124], [366, 148], [509, 212]],
      [[-271, 17], [-366, 166], [-295, 315]],
      [[-451, 230], [-309, 145], [-181, 168]],
      [[-94, 38], [11, -75], [131, -96], [159, -320]],
      [[490, 228], [295, 264], [4, 283]],
    ],
    fields: [[-28, -260, 55, 25], [286, 208, 37, 24]]
  },
  skku: {
    points: [
      ["1", 373, 216],
      ["33", 68, -80],
      ["20", -459, 85],
      ["8", 80, 222],
      ["7", 351, 76],
      ["9", 412, 314],
      ["40", 348, -40],
      ["32", 107, -206],
      ["31", 10, -207],
      ["50", -129, -128],
      ["61", -341, -40],
      ["62", -285, -75],
      ["G1", -283, 94],
      ["G2", 69, 79],
      ["G3", -276, -304],
    ],
    edge: [[-525, -199], [-284, -343], [-212, -200], [-32, -365], [133, -353], [209, -129], [465, -71], [525, 365], [-70, 335], [-232, 202], [-521, 161]],
    roads: [
      [[159, 373], [205, 144], [217, -262]],
      [[-454, -206], [-125, -4], [184, -2], [489, 9]],
      [[-97, -57], [-99, 153], [454, 139]],
      [[-449, 150], [-209, 173], [-97, 149]],
      [[-48, -18], [-44, -275], [146, -319]],
    ],
    fields: [[-286, 94, 77, 45], [73, 77, 61, 50]]
  },
  sogang: {
    points: [
      ["BW", 275, 49],
      ["A", 12, 18],
      ["L", -253, -83],
      ["GN", 192, -18],
      ["GA", -91, 131],
      ["PA", -168, 190],
      ["T", -136, 304],
      ["MA", -325, 174],
      ["M", -194, 121],
      ["I", -246, 66],
      ["E", -120, -37],
      ["CY", -154, -129],
      ["X", -307, -174],
      ["D", -446, -182],
      ["GH", -291, -283],
      ["GP", -181, -197],
      ["TE", -69, -268],
      ["J", -10, -237],
      ["R", 212, -153],
      ["RA", 80, -203],
      ["AS", 109, -190],
      ["K", 246, -52],
      ["AR", 435, -7],
      ["G1", 145, 300],
      ["G2", 6, -104],
      ["G3", 39, 129],
      ["G4", 482, 9],
    ],
    edge: [[-525, -224], [-415, -304], [-109, -365], [235, -237], [518, -207], [525, 1], [365, 245], [210, 365], [-244, 304], [-372, 209], [-359, -68]],
    roads: [
      [[161, 329], [199, 153], [107, 20], [-105, 64], [-424, -136]],
      [[-129, -338], [-237, -157], [-163, -35], [-39, -16], [199, -68], [487, 12]],
      [[460, 60], [368, 136], [159, 258], [-217, 275]],
      [[-388, -224], [-100, -184], [10, -214], [264, -110], [467, -49]],
      [[-309, 241], [-246, 123], [3, 73], [194, 171]],
    ],
    fields: [[10, -85, 92, 49], [91, 131, 51, 34]]
  },
  hanyang: {
    points: [
      ["105", -38, 185],
      ["401", 179, 41],
      ["804", 179, -319],
      ["204", 260, 271],
      ["101", 79, 183],
      ["102", 13, 151],
      ["104", 7, 231],
      ["106", -69, 161],
      ["107", -102, 102],
      ["108", 123, 279],
      ["109", 150, 250],
      ["201", 166, 330],
      ["206", 303, 208],
      ["207", 357, 193],
      ["208", 402, 159],
      ["301", 365, 92],
      ["305", 486, -27],
      ["405", 247, 49],
      ["406", 213, 92],
      ["407", 278, -4],
      ["501", 38, 46],
      ["504", -55, 95],
      ["505", -74, 16],
      ["604", -309, 142],
      ["701", 101, -34],
      ["706", 183, -133],
      ["801", -11, -138],
      ["306", 457, -100],
      ["507", -194, 4],
      ["508", -222, 82],
      ["212", 89, 100],
      ["211", 237, 137],
      ["807", -2, -348],
      ["809", -440, -332],
      ["810", -357, -296],
      ["G1", -264, 212],
    ],
    edge: [[-525, 80], [-416, -74], [-514, -356], [-341, -354], [-244, -226], [-11, -365], [271, -350], [525, -132], [499, 129], [206, 365], [-67, 220], [-277, 222], [-424, 139]],
    roads: [
      [[-265, 219], [-129, 155], [-142, 61], [37, 71], [143, 19], [194, -103], [312, -227]],
      [[12, 237], [184, 221], [189, 139], [511, 10]],
      [[-129, 68], [-220, 45], [-339, 90]],
      [[-1, 243], [147, 326], [260, 220]],
      [[-250, -108], [-67, -77], [181, -88], [293, -309]],
      [[-492, 58], [-390, -95], [-313, -201], [-367, -334]],
      [[454, -54], [211, -50], [138, 53], [475, 139]],
      [[-199, 37], [-40, -20], [77, -5], [199, 44]],
    ],
    fields: [[365, 91, 94, 52]]
  },
};

// Massing and landscaping are illustrative.
function campusGuide(places) {
  const campus = window.babdodukSchool;
  const layout = window.babdodukSeoul && seoulMaps[campus];
  const hanbat = campus === 'hanbat', hannam = campus === 'hannam';
  // Drawing units for each university's schematic, independent of the dining API.
  // Hanbat 2027 admissions guide p.72, Hannam Ojeong p.93 and CNU campusmap03.
  const anchors = layout ? Object.fromEntries(layout.points.map(([code,x,y]) => [code, [x,y]])) : {
    S2: [390, 447], B1: [232, 413],
    'W8-2': [556, 573], E5: [991, 582], N7: [483, 317], E9: [1210, 277],
    N14: [74, 147], N1: [666, 350], W7: [424, 575], W1: [861, 689]
  };
  const landmarks = layout ? layout.points.filter(([code]) => !window.babdodukSeoul.halls.includes(code)) : hanbat ? [
    ['N1', 337, 450],
    ['N2', 314, 429],
    ['N3', 358, 393],
    ['N4', 332, 404],
    ['N5', 338, 363],
    ['N6', 309, 385],
    ['N7', 311, 347],
    ['N8', 274, 340],
    ['N9', 295, 330],
    ['N10', 284, 421],
    ['N11', 280, 394],
    ['N12', 215, 352],
    ['N13', 178, 285],
    ['S0', 390, 490],
    ['S1', 388, 366],
    ['S3', 463, 472],
    ['S4', 437, 412],
    ['S5', 496, 451],
    ['S6', 455, 374],
    ['S7', 543, 420],
    ['S8', 497, 377],
    ['S9', 633, 364],
    ['S10', 545, 363],
    ['S11', 633, 346],
    ['D1', 705, 290],
    ['D2', 691, 309],
    ['D3', 695, 281],
    ['D4', 723, 265],
    ['D5', 741, 281],
    ['D6', 754, 271],
    ['D7', 664, 343],
    ['D8', 658, 317],
    ['Main', 346, 524],
    ['North', 188, 332],
    ['South', 583, 416],
  ] : hannam ? [
    ['1', 402, 390],
    ['2', 542, 374],
    ['3', 311, 422],
    ['4', 585, 435],
    ['5', 551, 496],
    ['6', 490, 316],
    ['6-1', 532, 333],
    ['7', 436, 636],
    ['9', 418, 303],
    ['10', 465, 582],
    ['11', 504, 438],
    ['12', 355, 367],
    ['13', 440, 344],
    ['14', 483, 472],
    ['15', 212, 485],
    ['16', 280, 587],
    ['17', 411, 498],
    ['18', 385, 336],
    ['19', 618, 352],
    ['20', 644, 317],
    ['21', 505, 493],
    ['22', 526, 622],
    ['23', 248, 383],
    ['24', 335, 357],
    ['25', 437, 598],
    ['26', 519, 461],
    ['28', 479, 696],
    ['30', 318, 687],
    ['33', 273, 358],
    ['34', 716, 257],
    ['38', 633, 564],
    ['40', 693, 512],
    ['41', 719, 535],
    ['42', 641, 612],
    ['43', 703, 607],
    ['44', 422, 615],
    ['45', 677, 577],
    ['46', 720, 632],
    ['47', 624, 640],
    ['48', 737, 601],
    ['50', 672, 643],
    ['56', 364, 568],
    ['61', 795, 558],
    ['62', 773, 567],
    ['65', 765, 586],
  ] : [
    ['N2', 800, 307],
    ['N2-1', 769, 272],
    ['N3', 651, 220],
    ['N4', 825, 192],
    ['N5-1', 476, 244],
    ['N5-2', 499, 60],
    ['N8', 570, 340],
    ['N9-1', 433, 371],
    ['N9-2', 351, 344],
    ['N10-1', 348, 225],
    ['N10-2', 315, 182],
    ['N10-3', 365, 272],
    ['N11', 164, 140],
    ['N12', 270, 62],
    ['N13-1', 144, 94],
    ['N13-2', 56, 82],
    ['N13-3', 43, 35],
    ['N15', 190, 400],
    ['N15-4', 127, 431],
    ['N15-6', 133, 353],
    ['W2', 777, 602],
    ['W3', 710, 536],
    ['W4', 462, 438],
    ['W5', 458, 474],
    ['W6', 505, 500],
    ['W8-1', 534, 620],
    ['W9', 282, 575],
    ['W10', 245, 650],
    ['W11-1', 308, 794],
    ['W11-2', 264, 735],
    ['W12-1', 581, 707],
    ['W12-2', 510, 681],
    ['W13', 679, 863],
    ['W14', 665, 811],
    ['W15', 192, 585],
    ['E1-1', 1421, 837],
    ['E1-2', 1353, 771],
    ['E1-3', 1223, 772],
    ['E2', 1225, 682],
    ['E3', 1100, 582],
    ['E4', 1290, 563],
    ['E5-1', 1046, 637],
    ['E6', 956, 489],
    ['E6-1', 955, 440],
    ['E7', 886, 390],
    ['E7-1', 979, 401],
    ['E8', 1107, 366],
    ['E10-1', 1300, 189],
    ['E10-2', 1220, 144],
    ['E11', 1384, 76],
    ['E12', 1442, 198],
    ['E13', 1260, 335],
    ['01', 1167, 869],
    ['02', 104, 518],
    ['03', 1438, 309],
  ];
  function point(x, y) {
    if (layout) return [x,y];
    if (hanbat) return [(x - 456) * 1.73, (y - 370) * 2.28];
    if (hannam) return [(x - 447) * 1.45, (y - 486) * 1.62];
    return [(x - 765) * .72, (y - 450) * .87];
  }
  function marker(code, name, nameEn, coords) {
    const [x, z] = point(...coords);
    return { code, name, nameEn, at: [x, -z], top: 38 };
  }
  const strings = window.BABDODUK_STR;
  const buildings = places.map(([code, key, name]) =>
    marker(code, name, strings.en['cnu.' + key], anchors[code]));
  for (const [code, x, y] of landmarks) {
    const key = layout ? 'home.landmark.' + campus + '.' + code : 'home.' + (campus === 'cnu' ? 'daedeok' : campus) + '.' + code;
    buildings.push(marker(code, strings.ko[key], strings.en[key], [x, y]));
  }
  const model = {
    camera: { position: [390, 1250, 1420], target: [0, 0, 0], sensor: 36, lens: 53 },
    sun: { color: [1, .96, .88], direction: [-.5, 1, .45] }
  };
  const ground = document.createElement('canvas');
  ground.width = 1200;
  ground.height = 900;
  const ctx = ground.getContext('2d');
  ctx.translate(600, 450);
  const boundary = layout ? layout.edge : hanbat ? [
    [143,285],[190,255],[334,315],[510,341],[691,202],[775,267],[675,353],[350,538],[180,338]
  ] : hannam ? [
    [89,428],[321,244],[536,244],[664,320],[718,243],[740,258],[608,440],[767,438],
    [810,564],[726,675],[581,644],[495,729],[246,703],[158,633],[281,600],[85,585]
  ] : [
    [5, 12], [311, 5], [426, 96], [489, 5], [707, 44], [960, 198], [1140, 70],
    [1400, 31], [1512, 147], [1490, 327], [1300, 436], [1515, 716], [1484, 881],
    [1140, 891], [877, 790], [721, 895], [180, 871], [60, 525]
  ];
  const edge = boundary.map(p => point(...p));
  const outline = new Path2D();
  edge.forEach(([x,z]) => outline.lineTo(x,z));
  outline.closePath();
  ctx.fillStyle = '#b1ca87';
  ctx.fill(outline);
  ctx.clip(outline);
  function oval(x, z, w, h, color) {
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.ellipse(x, z, w, h, 0, 0, Math.PI * 2);
    ctx.fill();
  }
  const fields = layout ? layout.fields : hanbat ? [[235,350,31,50],[598,376,42,31],[687,248,31,20]]
    : hannam ? [[200,488,102,70]] : [[174,286,48,33],[1322,270,44,23],[956,780,48,28]];
  for (const [u,v,w,h] of fields) {
    const [x,z] = point(u,v);
    oval(x,z,w,h,'#d69c82');
    oval(x,z,w-8,h-7,'#8cb377');
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = '#fff9dc';
    ctx.strokeRect(x-w*.6,z-h*.5,w*1.2,h);
  }
  if (hannam) {
    const [x,z] = point(445,523);
    oval(x,z,37,28,'#77b6ce');
  }
  const paths = layout ? layout.roads : hanbat ? [
    [[343,529],[363,471],[571,391],[642,325],[751,260]],
    [[363,471],[379,423],[291,405],[241,309],[185,269]],
    [[363,467],[296,441],[291,405],[320,323],[510,352],[552,331],[580,413]],
    [[365,377],[415,385],[459,432]],[[246,309],[183,334]],
    [[485,419],[509,367]],[[664,306],[689,332]],[[551,342],[679,239]]
  ] : hannam ? [
    [[278,590],[432,420],[495,344],[515,346],[615,397],[717,248]],
    [[260,445],[322,469],[385,484],[451,550],[589,625],[707,677]],
    [[309,550],[416,592],[489,663],[477,703]],
    [[501,339],[371,357],[173,423],[99,493]],
    [[615,397],[547,461],[641,520],[709,565],[805,550]],
    [[432,420],[296,387]],[[365,501],[547,542],[635,602]],
    [[300,610],[480,703]],[[577,545],[603,502],[686,491]]
  ] : [
    [[1167,894],[735,412],[517,412],[339,435],[80,518]],
    [[735,412],[835,311],[1136,339],[1183,221],[1346,225],[1460,323]],
    [[339,435],[277,338],[207,104],[206,11]],
    [[519,412],[542,308],[510,209],[446,146],[449,7]],
    [[510,209],[684,265],[785,363]],
    [[231,471],[394,531],[607,520],[747,468],[864,401]],
    [[315,503],[396,651],[635,650],[819,653],[922,625]],
    [[147,508],[156,691],[203,850],[445,840],[396,651]],
    [[638,650],[662,728],[609,819]],
    [[527,399],[705,391],[748,359]],
    [[953,649],[1164,558],[1358,616],[1480,712]],
    [[1091,791],[1227,734],[1441,731]],
    [[1178,222],[1143,109],[1361,104],[1410,153]],
    [[150,498],[91,298],[168,203],[231,195]],
    [[639,518],[635,650]], [[850,537],[993,517],[1067,553]],
    [[809,347],[970,356],[1070,334]]
  ];
  const roads = paths.map(path => path.map(p => point(...p)));
  ctx.lineJoin = 'round';
  roads.forEach((points, i) => {
    ctx.beginPath();
    points.forEach(([x,z]) => ctx.lineTo(x,z));
    ctx.lineWidth = i < 6 ? 24 : 13;
    ctx.strokeStyle = '#faf3df';
    ctx.stroke();
    ctx.lineWidth -= 8;
    ctx.strokeStyle = '#d9d2bc';
    ctx.stroke();
  });
  const blocks = [], trees = [];
  let seed = 702;
  function rand() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
  function block(x,z,w,d,h) {
    blocks.push([x,z,w,d,h]);
    ctx.shadowColor = '#54443170';
    ctx.shadowBlur = 11;
    ctx.shadowOffsetX = 6;
    ctx.shadowOffsetY = -7;
    ctx.fillStyle = '#dfcfb5';
    ctx.fillRect(x-w/2-7,z-d/2-7,w+14,d+14);
    ctx.shadowColor = 'transparent';
    ctx.fillStyle = '#fffaed';
    ctx.fillRect(x-w/2,z-d/2,w,d);
  }
  buildings.forEach(({at:[x,y]},i) => {
    const { code } = buildings[i];
    if (layout) {
      if ((campus === 'hanyang' && code === '301') || (campus === 'sogang' && code === 'G2') ||
          (campus === 'skku' && code.startsWith('G') && code !== 'G3')) return;
      const gate = code.startsWith('G') && code.length === 2 && /[0-9]/.test(code[1]);
      const h = gate ? 12 : 20 + Math.round(rand()*6)*4;
      const w = gate ? 14 : 39 + Math.round(rand()*24);
      block(x,-y,w,19,h);
      if (!gate) {
        block(x-w/2+6,-y+14,13,30,h-7);
        if (i%3 === 0) block(x+w/2-7,-y+14,14,30,h);
        if (i%4 === 0) block(x,-y-22,w*.8,13,h-10);
      }
      return;
    }
    if (hannam && code === '15') return;
    if (code.startsWith('0') || ['Main','North','South','16','34'].includes(code)) {
      block(x-9,-y,6,6,13);
      block(x+9,-y,6,6,13);
      return;
    }
    const large = hanbat ? ['S1','S2','S7'].includes(code)
      : hannam ? ['B1','7','9','10','11','56'].includes(code)
      : ['N1','W2','W3','W7','E2','E6','N15','W11-1'].includes(code);
    const wide = large || campus === 'cnu' && ['E10-1','E10-2','W10','W11-2','W12-1','N12'].includes(code);
    const w = large ? 85 : wide ? 68 : 27 + rand()*14;
    const h = large ? 32 : 14 + Math.floor(rand()*5)*4;
    block(x,-y,w,16,h);
    if (large || i%3 === 0) block(x-w/2+6,-y+14,12,22,h-4);
    if (wide) block(x+w/2-6,-y+14,12,22,h-4);
    if (campus === 'cnu' && ['W3','E2'].includes(code)) block(x,-y+28,w,12,h);
    if (code === 'W14') oval(x,-y,29,18,'#ceb999');
  });
  if (campus === 'cnu') {
    // Residence halls and annexes share the same campus codes.
    for (const [u,v] of [[557,108],[568,165],[649,135],[495,110],[604,158],
      [1133,622],[1205,525],[1256,616],[375,815],[1480,736],[316,641],[946,463]]) {
      const [x,z] = point(u,v);
      block(x,z,35,15,26);
      block(x+12,z+10,11,20,31);
    }
  }
  const greens = ['#649652','#78a855','#508453','#8cba66'];
  const surface = ctx.getImageData(0,0,1200,900).data;
  for (let i=0; i<1750; i++) {
    const x = Math.floor(rand()*1080)-540, z = Math.floor(rand()*764)-382;
    if (surface[((z+450)*1200+x+600)*4] !== 177) continue;
    const r = 3 + rand()*5, color = greens[i%greens.length];
    trees.push([x,z,r,color]);
    oval(x+3,z-3,r+1,r+1,'#47662e36');
    oval(x,z,r,r,color);
  }
  function build(scene) {
    const shape = new THREE.Shape(edge.map(([x,z]) => new THREE.Vector2(x,-z)));
    const base = new THREE.ExtrudeGeometry(shape, { depth: 24, bevelEnabled: false });
    base.rotateX(-Math.PI/2);
    base.translate(0,-25,0);
    scene.add(new THREE.Mesh(base,new THREE.MeshLambertMaterial({ color: 0xb59571 })));
    const tex = new THREE.CanvasTexture(ground);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(1200,900),
      new THREE.MeshBasicMaterial({ map: tex, alphaTest: .4 }));
    plane.rotation.x = -Math.PI/2;
    scene.add(plane);
    const cubes = [];
    for (const [x,z,w,d,h] of blocks) {
      cubes.push([x,h/2,z,w,h,d,0xf2e5cd],[x,h,z,w+2,2,d+2,0xd3c2a8],
        [x+w*.22,h+2,z,9,4,8,0xede2ce]);
      for (let y=6; y<h-1; y+=5) cubes.push([x,y,z,w+.3,2.1,d+.3,0x99a69e]);
    }
    function instances(geometry, parts) {
      const inst = new THREE.InstancedMesh(geometry, new THREE.MeshLambertMaterial(), parts.length);
      const matrix = new THREE.Matrix4();
      parts.forEach(([x,y,z,w,h,d,color],i) => {
        inst.setMatrixAt(i,matrix.makeScale(w,h,d).setPosition(x,y,z));
        inst.setColorAt(i,new THREE.Color(color));
      });
      scene.add(inst);
    }
    instances(new THREE.BoxGeometry(), cubes);
    instances(new THREE.IcosahedronGeometry(1,1),trees.map(([x,z,r,c]) => [x,r,z,r,r*1.45,r,c]));
  }
  return { buildings, model, ground, build,
    dining: new Set(layout ? window.babdodukSeoul.halls : places.slice(0, 5).map(place => place[0])),
    initial: campus === 'cnu' ? '' : places[0][0] };
}

export function mount(stage, options) {
  const opts = Object.assign({ lang: () => 'ko', t: (k, f) => f, onOpen: () => {}, onFull: null, base: 'data/campus/' }, options || {});
  const BASE = opts.base;
  const pinsLayer = stage.querySelector('.home-map-pins');
  const card = stage.querySelector('.home-map-card');
  const note = stage.parentElement.querySelector('.home-map-note');
  const state = { table: null, model: null, day: null, items: [], groups: [], selected: '', ready: false };
  let renderer = null, scene = null, camera = null, controls = null, buildings = null, buildingMat = null, frame = 0, visible = true;
  let destroyed = false;

  const guide = window.babdodukPartner ? campusGuide(window.BabdodukKaistMenu.cnuPlaces) : null;
  let destination = guide ? guide.initial : '';
  const tables = (guide ? Promise.resolve([guide, guide.model]) : Promise.all([
    fetch(BASE + 'buildings.json').then((r) => r.json()),
    fetch(BASE + 'model.json').then((r) => r.json()),
  ])).then(([table, model]) => {
    state.table = table;
    state.model = model;
    state.ready = true;
    if (guide) {
      guide.ground.className = 'home-map-poster';
      guide.ground.setAttribute('aria-hidden', 'true');
      stage.prepend(guide.ground);
      const code = new URLSearchParams(location.search).get('building');
      if (row(code)) destination = code;
      state.day = state.day || 'guide';
    }
    layoutPins();
  });

  function posterCamera() {
    const m = state.model.camera;
    const cam = new THREE.PerspectiveCamera(fovFor(m, stage.clientWidth / Math.max(1, stage.clientHeight)),
      stage.clientWidth / Math.max(1, stage.clientHeight), 10, 20000);
    cam.position.fromArray(m.position);
    cam.lookAt(new THREE.Vector3().fromArray(m.target));
    cam.updateMatrixWorld();
    return cam;
  }
  function fovFor(m, aspect) {
    const hfov = 2 * Math.atan(m.sensor / 2 / m.lens);
    return THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(hfov / 2) / aspect));
  }

  // ---- the live model ----------------------------------------------------------------------------
  function start() {
    if (!webgl() || destroyed) return;
    const canvas = stage.querySelector('.home-map-canvas');
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'low-power' });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    scene = new THREE.Scene();
    const m = state.model;
    const sun = new THREE.DirectionalLight(new THREE.Color().setRGB(...m.sun.color, THREE.SRGBColorSpace), 1.9);
    sun.position.fromArray(m.sun.direction).multiplyScalar(1000);
    scene.add(sun, new THREE.HemisphereLight(0xfff8ee, 0xcbbca6, 2.6));
    camera = posterCamera();
    controls = new OrbitControls(camera, canvas);
    controls.target.fromArray(m.camera.target);
    state.homeDist = camera.position.distanceTo(controls.target);
    controls.enablePan = false;
    controls.enableZoom = false;
    controls.enableDamping = !reduceMotion();
    controls.mouseButtons = { LEFT: THREE.MOUSE.PAN, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.ROTATE };
    controls.touches = { ONE: THREE.TOUCH.PAN, TWO: THREE.TOUCH.DOLLY_ROTATE };
    controls.screenSpacePanning = false;
    controls.zoomToCursor = true;
    controls.rotateSpeed = 0.5;
    controls.minPolarAngle = 0.22;
    controls.maxPolarAngle = 1.12;
    controls.addEventListener('change', () => { keepOnIsland(); requestRender(); });
    controls.update();
    interaction();
    canvas.addEventListener('pointerenter', (e) => {
      if (state.taught || e.pointerType !== 'mouse') return;
      state.taught = true;
      hint(opts.t('home.map.dragHint', '끌어서 이동 · 오른쪽 끌기로 회전 · Ctrl + 스크롤로 확대'), 2600);
    });
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());
    canvas.addEventListener('wheel', (e) => {
      if (stage.closest('dialog') || e.ctrlKey || e.metaKey) return;
      e.stopImmediatePropagation();
      hint();
    }, { capture: true });
    tools();

    if (guide) {
      guide.build(scene);
      resize();
      renderer.render(scene, camera);
      stage.setAttribute('data-state', 'live');
      return;
    }
    const draco = new DRACOLoader().setDecoderPath(new URL('./vendor/three-0.186.1/addons/libs/draco/', import.meta.url).href);
    const loader = new GLTFLoader().setDRACOLoader(draco);
    const light = new THREE.TextureLoader().loadAsync(BASE + 'ground-light.webp');
    Promise.all([loader.loadAsync(BASE + 'campus.glb'), light]).then(([gltf, lightTex]) => {
      if (destroyed) return;
      lightTex.colorSpace = THREE.NoColorSpace;
      lightTex.flipY = false;
      lightTex.anisotropy = 4;
      const pal = m.palette;
      const groundColor = { base: pal.base_top, paths: pal.path, roads: pal.road };
      const protos = [];
      gltf.scene.traverse((o) => {
        if (!o.isMesh) return;
        const name = (o.name || '').replace(/_\d+$/, '');
        if (o.parent && /^ground/.test(o.parent.name) || /^ground/.test(name)) {
          const key = (o.material && o.material.name) || 'grass';
          const color = groundColor[key] || pal[key] || pal.grass;
          o.material = new THREE.MeshBasicMaterial({ color: srgb(color), map: lightTex });
        } else if (/^island_sides/.test(name)) {
          o.material = new THREE.MeshLambertMaterial({ color: srgb(pal.base_side) });
        } else if (/^buildings/.test(name) || (o.parent && /^buildings/.test(o.parent.name))) {
          buildingMat = buildingMat || buildingMaterial(pal);
          o.material = buildingMat;
          buildings = o;
        } else if (/^landmarks/.test(name) || (o.parent && /^landmarks/.test(o.parent.name))) {
          const key = ((o.material && o.material.name) || 'stone').replace(/\.\d+$/, '');
          o.material = new THREE.MeshLambertMaterial({ color: srgb(pal[key] || pal.stone || pal.wall),
                                                       emissive: key === 'jet' ? srgb([0.35, 0.4, 0.45]) : 0x000000 });
        } else if (/^units/.test(name)) {
          o.material = new THREE.MeshLambertMaterial({ color: srgb(pal.unit) });
        } else if (/^tree\d/.test(name) || (o.parent && /^tree\d/.test(o.parent.name))) {
          protos.push(o);
        }
      });
      const byShape = {};
      protos.forEach((o) => {
        const shape = Number(((o.parent && /^tree\d/.test(o.parent.name) ? o.parent.name : o.name).match(/tree(\d)/) || [0, 0])[1]);
        (byShape[shape] = byShape[shape] || []).push(o);
        o.visible = false;
      });
      const mtx = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
      Object.keys(byShape).forEach((shape) => {
        const list = m.trees.filter((t) => t[4] === Number(shape));
        byShape[shape].forEach((part) => {
          const isTrunk = part.material && /trunk/.test(part.material.name);
          const color = isTrunk ? pal.trunk : pal.crown[Number(shape) % pal.crown.length];
          const inst = new THREE.InstancedMesh(part.geometry, new THREE.MeshLambertMaterial({ color: srgb(color), flatShading: !isTrunk }), list.length);
          list.forEach((t, i) => {
            q.setFromAxisAngle(up, t[3]);
            mtx.compose(new THREE.Vector3(t[0], 0.38, t[1]), q, new THREE.Vector3(t[2], t[2], t[2]));
            inst.setMatrixAt(i, mtx);
          });
          scene.add(inst);
        });
      });
      scene.add(gltf.scene);
      highlight();
      resize();
      renderer.render(scene, camera);
      stage.setAttribute('data-state', 'live');
    }).catch(() => stage.setAttribute('data-state', 'poster'));
  }

  function requestRender() {
    if (!renderer || frame || !visible) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      if (controls.enableDamping && controls.update()) requestRender();
      renderer.render(scene, camera);
      layoutPins();
    });
  }
  function interaction() {
    if (!controls) return;
    const full = !!stage.closest('dialog');
    controls.enableZoom = true;
    controls.screenSpacePanning = false;
    controls.minDistance = 400;
    controls.maxDistance = state.homeDist * (full ? 1.4 : 1.25);
    controls.enablePan = true;
    fit(full);
    const fullButton = stage.querySelector('[data-map-act="full"]');
    if (fullButton) fullButton.hidden = full || !opts.onFull;
  }
  function keepOnIsland() {
    const t = controls.target, home = state.model.camera.target;
    const ratio = camera.position.distanceTo(t) / state.homeDist;
    const lim = THREE.MathUtils.clamp(80 + 520 * (1 - ratio), 80, 450);
    const cx = THREE.MathUtils.clamp(THREE.MathUtils.clamp(t.x, home[0] - lim, home[0] + lim), -445, 535);
    const cz = THREE.MathUtils.clamp(THREE.MathUtils.clamp(t.z, home[2] - lim, home[2] + lim), -427, 536);
    if (cx !== t.x || cz !== t.z || t.y !== 0) {
      const shift = new THREE.Vector3(cx - t.x, -t.y, cz - t.z);
      t.add(shift);
      camera.position.add(shift);
    }
  }
  let glide = 0;
  function moveTo(position, target) {
    cancelAnimationFrame(glide);
    const p0 = camera.position.clone(), t0 = controls.target.clone(), start = performance.now();
    const step = (now) => {
      const k = reduceMotion() ? 1 : Math.min(1, (now - start) / 260);
      const e = 1 - Math.pow(1 - k, 3);
      camera.position.lerpVectors(p0, position, e);
      controls.target.lerpVectors(t0, target, e);
      controls.update();
      requestRender();
      if (k < 1) glide = requestAnimationFrame(step);
    };
    glide = requestAnimationFrame(step);
  }
  function zoomBy(factor) {
    if (!controls) return;
    const dir = camera.position.clone().sub(controls.target);
    const d = THREE.MathUtils.clamp(dir.length() * factor, controls.minDistance, controls.maxDistance);
    moveTo(controls.target.clone().add(dir.setLength(d)), controls.target.clone());
  }
  function home() {
    state.fitted = false;
    moveTo(new THREE.Vector3().fromArray(state.model.camera.position), new THREE.Vector3().fromArray(state.model.camera.target));
  }
  function tools() {
    if (stage.querySelector('.home-map-tools')) return;
    const box = document.createElement('div');
    box.className = 'home-map-tools';
    box.innerHTML = [['in', 'home.map.zoomIn', '확대', '＋'], ['out', 'home.map.zoomOut', '축소', '−'],
      ['home', 'home.map.reset', '처음 위치', '⟲'], ['full', 'home.map.full', '크게 보기', '⤢']]
      .map(([act, key, fallback, glyph]) => '<button type="button" class="home-map-tool" data-map-act="' + act +
        '" data-key="' + key + '" aria-label="' + esc(opts.t(key, fallback)) + '" title="' + esc(opts.t(key, fallback)) +
        '"><span aria-hidden="true">' + glyph + '</span></button>').join('');
    const tip = document.createElement('p');
    tip.className = 'home-map-hint';
    tip.setAttribute('aria-hidden', 'true');
    tip.hidden = true;
    stage.append(box, tip);
    interaction();
  }
  let hintTimer = 0;
  function hint(text, ms) {
    const tip = stage.querySelector('.home-map-hint');
    if (!tip) return;
    const mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
    tip.textContent = (text || (mac ? opts.t('home.map.wheelHintMac', '⌘ + 스크롤로 확대해요')
      : opts.t('home.map.wheelHint', 'Ctrl + 스크롤로 확대해요'))).replace('Ctrl', mac ? '⌘' : 'Ctrl');
    tip.hidden = false;
    clearTimeout(hintTimer);
    hintTimer = setTimeout(() => { tip.hidden = true; }, ms || 1400);
  }
  function fit(full) {
    if (full && !state.fitted && state.groups.length) {
      const pts = state.groups.map((g) => row(g.code)).map((r) => new THREE.Vector3(r.at[0], 0, -r.at[1]));
      const centre = pts.reduce((a, q) => a.add(q), new THREE.Vector3()).multiplyScalar(1 / pts.length);
      const spread = Math.max(220, ...pts.map((q) => q.distanceTo(centre)));
      const dir = camera.position.clone().sub(controls.target).normalize();
      controls.target.copy(centre);
      camera.position.copy(centre).add(dir.multiplyScalar(Math.min(state.homeDist, spread * 5.5)));
      controls.update();
      state.fitted = true;
    } else if (!full && state.fitted) {
      camera.position.fromArray(state.model.camera.position);
      controls.target.fromArray(state.model.camera.target);
      controls.update();
      state.fitted = false;
    }
  }
  function resize() {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    interaction();
    if (renderer) {
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.fov = fovFor(state.model.camera, w / h);
      camera.updateProjectionMatrix();
      requestRender();
    }
    layoutPins();
  }

  // ---- pins ----------------------------------------------------------------------------------------
  const NEAR_X = 58, NEAR_Y = 36;
  function group(items) {
    const byCode = new Map();
    const unplaced = [];
    items.forEach((item) => {
      const where = place(item.ev.location, state.table);
      if (!where.placed) return unplaced.push(item);
      if (!byCode.has(where.code)) byCode.set(where.code, { code: where.code, items: [], others: 0 });
      const g = byCode.get(where.code);
      g.items.push(item);
      g.others = Math.max(g.others, where.others);
    });
    const groups = Array.from(byCode.values());
    groups.sort((a, b) => String(a.items[0].ev.startAt).localeCompare(String(b.items[0].ev.startAt)));
    return { groups, unplaced };
  }
  function row(code) {
    return state.table.buildings.find((r) => r.code === code);
  }
  function buildingName(code) {
    const r = row(code);
    return opts.lang() === 'en' ? r.nameEn : r.name;
  }
  function membersOf(key) {
    return key.split(',').map((code) => state.groups.find((g) => g.code === code)).filter(Boolean);
  }
  function pinLabel(members) {
    if (guide) {
      const code = members[0].code;
      return { time: code, count: 1, text: code + ' · ' + buildingName(code) };
    }
    const items = members.flatMap((g) => g.items);
    const first = items[0];
    const time = hm(first.ev.startAt);
    const more = items.length > 1 ? ' ' + opts.t('home.map.more', '외 {n}개').replace('{n}', items.length - 1) : '';
    const places = members.map((g) => g.code + ' ' + buildingName(g.code)).join(', ');
    return { time, count: items.length, text: time + ' ' + first.ev.title + more + ', ' + places };
  }
  function renderPins() {
    if (!state.ready || !state.day) return;
    const groups = guide ? (destination ? [{code: destination, items: []}] : []) : group(state.items).groups;
    state.groups = groups;
    state.sig = '';
    if (guide && note) {
      let picker = note.querySelector('select');
      if (!picker) {
        picker = document.createElement('select');
        note.append(picker);
        picker.onchange = () => {
          destination = picker.value;
          closeCard();
          if (controls && destination) {
            const [x, y] = row(destination).at;
            const target = new THREE.Vector3(x, 0, -y);
            const offset = new THREE.Vector3().fromArray(state.model.camera.position).multiplyScalar(.46);
            moveTo(target.clone().add(offset), target);
          } else if (controls) home();
          renderPins();
        };
      }
      const label = opts.t('home.cnuAttribution');
      picker.setAttribute('aria-label', label);
      picker.replaceChildren(new Option(label, ''), ...guide.buildings.map(({code}) =>
        new Option(code + ' · ' + buildingName(code), code)));
      picker.value = destination;
    } else if (note) note.textContent = opts.t('home.map.attribution', '지도 데이터: OpenStreetMap');
    if (!groups.length) pinsLayer.innerHTML = '';
    highlight();
    layoutPins();
  }
  function layoutPins() {
    if (!state.ready || !state.groups.length) return;
    const cam = camera || posterCamera();
    const w = stage.clientWidth, h = stage.clientHeight, v = new THREE.Vector3();
    const spots = state.groups.map((g) => {
      const r = row(g.code);
      if (guide && !camera) {
        return { g, x: w/2+r.at[0]*w/1200, y: h/2-r.at[1]*h/900, front: true };
      }
      v.set(r.at[0], r.top + PIN_LIFT, -r.at[1]).project(cam);
      return { g, x: (v.x + 1) / 2 * w, y: (1 - v.y) / 2 * h, front: v.z < 1 };
    });
    const clusters = [];
    spots.forEach((s) => {
      const near = clusters.find((c) => Math.abs(c.x - s.x) < NEAR_X && Math.abs(c.y - s.y) < NEAR_Y);
      if (near) near.members.push(s.g);
      else clusters.push({ x: s.x, y: s.y, front: s.front, members: [s.g] });
    });
    const sig = clusters.map((c) => c.members.map((g) => g.code).join(',')).join('|') + '/' + opts.lang();
    if (sig !== state.sig) {
      state.sig = sig;
      const focused = document.activeElement && pinsLayer.contains(document.activeElement)
        ? document.activeElement.getAttribute('data-codes') : '';
      pinsLayer.innerHTML = clusters.map((c) => {
        const key = c.members.map((g) => g.code).join(',');
        const l = pinLabel(c.members);
        const live = guide || c.members.some((g) => g.items.some((it) => it.active));
        return '<button type="button" class="home-map-pin' + (live ? '' : ' is-past') + '" data-codes="' + esc(key) +
          '" aria-label="' + esc(l.text) + '" aria-expanded="' + (key === state.selected) + '" aria-controls="homeMapCard">' +
          '<span class="home-map-pin-time">' + esc(l.time) + '</span>' +
          (l.count > 1 ? '<span class="home-map-pin-count">' + l.count + '</span>' : '') + '</button>';
      }).join('');
      if (state.selected && !clusters.some((c) => c.members.map((g) => g.code).join(',') === state.selected)) closeCard();
      const back = focused && pinsLayer.querySelector('[data-codes^="' + focused.split(',')[0] + '"]');
      if (back) back.focus({ preventScroll: true });
    }
    clusters.forEach((c, i) => {
      const pin = pinsLayer.children[i];
      const inside = c.front && c.x >= 8 && c.x <= w - 8 && c.y >= 30 && c.y <= h - 4;
      pin.hidden = !inside;
      pin.style.setProperty('--x', c.x.toFixed(1) + 'px');
      pin.style.setProperty('--y', c.y.toFixed(1) + 'px');
      if (!inside && pin.getAttribute('data-codes') === state.selected) select('');
    });
    if (state.selected) placeCard();
  }
  function idOf(code) {
    return state.table.buildings.findIndex((r) => r.code === code) + 1;
  }
  function highlight() {
    if (!buildings) return requestRender();
    const u = buildings.material.userData.uniforms;
    u.uIds.value.fill(0);
    state.groups.slice(0, 16).forEach((g, i) => { u.uIds.value[i] = idOf(g.code); });
    u.uSel.value = state.selected ? idOf(state.selected.split(',')[0]) : 0;
    requestRender();
  }

  // ---- the card ------------------------------------------------------------------------------------
  function eventHtml(item) {
    const ev = item.ev;
    const F = window.BabdodukFreeFood;
    const food = F && F.hasFood(ev) ? F.dishLabel(ev, opts.t) : '';
    const url = F ? F.signUp(ev).url : '';
    const reg = /^https?:\/\//i.test(url) ? url : '';
    return '<li class="home-map-card-ev">' +
      '<p class="home-map-card-title">' + esc(ev.title) + '</p>' +
      '<p class="home-map-card-meta">' + esc(hm(ev.startAt)) + (ev.location && ev.location.room ? ' · ' + esc(ev.location.room) : '') +
      (food ? ' · ' + esc(food) : '') + '</p>' +
      '<p class="home-map-card-actions">' +
      (reg ? '<a class="home-map-card-link" href="' + esc(reg) + '" target="_blank" rel="noopener noreferrer">' + esc(opts.t('home.map.register', '신청하기')) + '</a>' : '') +
      '<button type="button" class="home-map-card-open" data-ev="' + esc(ev.id) + '">' + esc(opts.t('home.map.open', '일정에서 보기')) + '</button></p></li>';
  }
  function placeHtml(g) {
    return '<p class="home-map-card-place"><span class="home-map-card-code">' + esc(g.code) + '</span> ' + esc(buildingName(g.code)) +
      (g.others ? ' <span class="home-map-card-more">' + esc(opts.t('home.map.otherPlaces', '외 {n}곳').replace('{n}', g.others)) + '</span>' : '') + '</p>';
  }
  function cardHtml(members) {
    const close = '<button type="button" class="home-map-card-close" aria-label="' + esc(opts.t('home.map.close', '닫기')) + '">×</button>';
    if (guide) {
      const code = members[0].code;
      const meal = guide.dining.has(code);
      // Hall 1 publishes an undated board, outside the daily menu filter.
      const board = code === 'W8-2' && !document.getElementById('cnuLocal');
      const href = board ? 'https://mobileadmin.cnu.ac.kr/food/index.jsp'
        : meal ? 'ggongbab.html?school=' + window.babdodukSchool + '&amp;building=' + code + '#menu' :
        esc(window.babdodukCampusMap);
      return '<div class="home-map-card-head">' + placeHtml(members[0]) + close + '</div>' +
        '<div class="home-map-card-body"><a class="home-map-card-link" href="' + href + '">' +
        esc(opts.t(board ? 'cnu.source' : meal ? 'cnu.useHall' : 'cnu.mapSource')) + '</a></div>';
    }
    return '<div class="home-map-card-head">' + placeHtml(members[0]) + close + '</div>' +
      '<div class="home-map-card-body">' +
      members.map((g, i) => '<div class="home-map-card-group">' + (i ? placeHtml(g) : '') +
        '<ul class="home-map-card-list">' + g.items.map(eventHtml).join('') + '</ul></div>').join('') + '</div>';
  }
  function placeCard() {
    const pin = pinsLayer.querySelector('[data-codes="' + state.selected + '"]');
    if (!pin || card.hidden) return;
    const x = parseFloat(pin.style.getPropertyValue('--x')), y = parseFloat(pin.style.getPropertyValue('--y'));
    const w = stage.clientWidth, h = stage.clientHeight, cw = card.offsetWidth, ch = card.offsetHeight;
    const left = Math.max(6, Math.min(w - cw - 6, x - cw / 2));
    const top = y - 56 - ch >= 6 ? y - 56 - ch : Math.max(6, Math.min(y + 10, h - ch - 6));
    card.style.left = left.toFixed(1) + 'px';
    card.style.top = top.toFixed(1) + 'px';
  }
  function closeCard() {
    state.selected = '';
    card.hidden = true;
    card.innerHTML = '';
  }
  function select(key, focusCard) {
    const members = key ? membersOf(key) : [];
    if (!members.length) closeCard();
    else {
      state.selected = key;
      card.innerHTML = cardHtml(members);
      if (guide) {
        const C = window.babdodukCampus;
        const r = row(members[0].code);
        const item = {code:r.code, name:r.name, en:r.nameEn || r.name};
        const save = C.el('button', '', 'campus-link');
        const paint = () => {
          const saved = C.list('places').some(p => p.code === item.code);
          save.textContent = (saved ? '★ ' : '☆ ') + C.text(saved ? 'savedPlace' : 'savePlace');
          save.setAttribute('aria-pressed', String(saved));
        };
        paint();
        save.onclick = () => {
          if (C.change('places', item, save.getAttribute('aria-pressed') === 'true')) paint();
          else save.textContent = C.text('failed');
        };
        card.querySelector('.home-map-card-body').append(save);
      }
      card.hidden = false;
      placeCard();
      if (focusCard) card.querySelector('.home-map-card-close').focus();
    }
    Array.prototype.forEach.call(pinsLayer.children, (pin) => {
      pin.setAttribute('aria-expanded', String(pin.getAttribute('data-codes') === state.selected));
    });
    highlight();
  }

  function onClick(e) {
    const pin = e.target.closest('.home-map-pin');
    if (pin) return select(pin.getAttribute('data-codes') === state.selected ? '' : pin.getAttribute('data-codes'), false);
    if (e.target.closest('.home-map-card-close')) return closeAndReturn();
    const open = e.target.closest('.home-map-card-open');
    if (open) return opts.onOpen(open.getAttribute('data-ev'));
    const tool = e.target.closest('[data-map-act]');
    if (!tool) return;
    const act = tool.getAttribute('data-map-act');
    if (act === 'in') zoomBy(0.65);
    else if (act === 'out') zoomBy(1 / 0.65);
    else if (act === 'home') home();
    else if (act === 'full' && opts.onFull) opts.onFull();
  }
  function closeAndReturn() {
    const key = state.selected;
    select('');
    const back = pinsLayer.querySelector('[data-codes="' + key + '"]');
    if (back) back.focus();
  }
  function onKey(e) {
    if (e.key !== 'Escape' || !state.selected) return;
    e.stopPropagation();
    e.preventDefault();
    closeAndReturn();
  }
  stage.addEventListener('click', onClick);
  stage.addEventListener('keydown', onKey);
  const ro = new ResizeObserver(resize);
  ro.observe(stage);
  const io = new IntersectionObserver((entries) => {
    visible = entries.some((en) => en.isIntersecting);
    if (visible) requestRender();
  });
  io.observe(stage);

  tables.then(() => {
    renderPins();
    const saveData = navigator.connection && navigator.connection.saveData;
    if (!saveData) (window.requestIdleCallback || ((f) => setTimeout(f, 300)))(start);
  });

  return {
    show(detail) {
      state.day = detail.day;
      state.items = (detail.items || []).filter((it) => it.food || (it.ev && it.ev.giveaway));
      closeCard();
      if (state.ready) renderPins();
    },
    relabel() {
      if (!state.ready) return;
      stage.querySelectorAll('[data-map-act]').forEach((b) => {
        const label = opts.t(b.getAttribute('data-key'), b.getAttribute('aria-label'));
        b.setAttribute('aria-label', label);
        b.setAttribute('title', label);
      });
      const key = state.selected;
      renderPins();
      if (key) select(key, false);
    },
    destroy() {
      destroyed = true;
      ro.disconnect();
      io.disconnect();
      stage.removeEventListener('click', onClick);
      stage.removeEventListener('keydown', onKey);
      if (renderer) renderer.dispose();
    },
  };
}
