// Generated from verification/*.json and examples/. Do not hand-edit.
export const CASES = {
  "compact": {
    "config": {
      "name": "BC-160 Compact",
      "width": 160,
      "depth": 120,
      "height": 58,
      "base": 3.8,
      "wall": 3.2,
      "lid": 3.0,
      "panel": 3.0,
      "clearance": 0.25,
      "tray": {
        "pitch_x": 96,
        "pitch_y": 58,
        "thickness": 2.2,
        "standoff": 8
      },
      "vent": {
        "banks": 2,
        "slots": 10,
        "length": 26,
        "width": 4.0,
        "pitch": 8.0,
        "bank_gap": 12
      },
      "front": [
        {
          "kind": "rounded_rect",
          "x": -26,
          "z": 32,
          "width": 46,
          "height": 21,
          "radius": 2.4
        },
        {
          "kind": "circle",
          "x": 20,
          "z": 32,
          "diameter": 18
        },
        {
          "kind": "circle",
          "x": 43,
          "z": 32,
          "diameter": 7.5
        }
      ],
      "rear": [
        {
          "kind": "rounded_rect",
          "x": -30,
          "z": 30,
          "width": 28,
          "height": 18,
          "radius": 2
        },
        {
          "kind": "circle",
          "x": 7,
          "z": 30,
          "diameter": 13
        },
        {
          "kind": "circle",
          "x": 30,
          "z": 30,
          "diameter": 8
        }
      ]
    },
    "name": "BC-160 Compact",
    "intro": "Компактная модель: приборное окно, круглые вырезы и двухсекционная вентиляция.",
    "alt": "Изометрический рендер компактного корпуса BenchCase",
    "image": "assets/compact.webp",
    "solids": 29,
    "pairs": 406,
    "clashes": 0,
    "probes": 68,
    "step": true,
    "triangles": 34116,
    "files": {
      "assembly.step": 1509548,
      "bom.csv": 1343,
      "config.json": 1026,
      "verification.json": 22284,
      "candidate_parts_mm.zip": 210054,
      "assembly.glb": 1266540
    }
  },
  "wide": {
    "config": {
      "name": "BC-240 Wide",
      "width": 240,
      "depth": 180,
      "height": 78,
      "base": 4.5,
      "wall": 4.0,
      "lid": 3.5,
      "panel": 3.5,
      "clearance": 0.3,
      "tray": {
        "pitch_x": 170,
        "pitch_y": 110,
        "thickness": 3.0,
        "standoff": 11
      },
      "vent": {
        "banks": 2,
        "slots": 17,
        "length": 37,
        "width": 5,
        "pitch": 9,
        "bank_gap": 16
      },
      "front": [
        {
          "kind": "rounded_rect",
          "x": -45,
          "z": 43,
          "width": 78,
          "height": 32,
          "radius": 3.3
        },
        {
          "kind": "circle",
          "x": 27,
          "z": 45,
          "diameter": 24
        },
        {
          "kind": "circle",
          "x": 63,
          "z": 45,
          "diameter": 16
        },
        {
          "kind": "circle",
          "x": 85,
          "z": 35,
          "diameter": 9
        }
      ],
      "rear": [
        {
          "kind": "rounded_rect",
          "x": -53,
          "z": 40,
          "width": 42,
          "height": 24,
          "radius": 3
        },
        {
          "kind": "rounded_rect",
          "x": 7,
          "z": 40,
          "width": 29,
          "height": 22,
          "radius": 2.5
        },
        {
          "kind": "circle",
          "x": 49,
          "z": 42,
          "diameter": 19
        },
        {
          "kind": "circle",
          "x": 81,
          "z": 42,
          "diameter": 11
        }
      ]
    },
    "name": "BC-240 Wide",
    "intro": "Широкая панель с вырезами, увеличенная монтажная пластина и два банка вентиляции.",
    "alt": "Изометрический рендер широкого корпуса BenchCase",
    "image": "assets/wide.webp",
    "solids": 29,
    "pairs": 406,
    "clashes": 0,
    "probes": 86,
    "step": true,
    "triangles": 38796,
    "files": {
      "assembly.step": 1808737,
      "bom.csv": 1342,
      "config.json": 1240,
      "verification.json": 24108,
      "candidate_parts_mm.zip": 252734,
      "assembly.glb": 1436508
    }
  },
  "service": {
    "config": {
      "name": "BC-180 Service",
      "width": 180,
      "depth": 150,
      "height": 96,
      "base": 4.2,
      "wall": 3.8,
      "lid": 3.2,
      "panel": 4.0,
      "clearance": 0.35,
      "tray": {
        "pitch_x": 112,
        "pitch_y": 84,
        "thickness": 2.8,
        "standoff": 12
      },
      "vent": {
        "banks": 1,
        "slots": 13,
        "length": 48,
        "width": 4.5,
        "pitch": 8,
        "bank_gap": 10
      },
      "front": [],
      "rear": [
        {
          "kind": "rounded_rect",
          "x": -31,
          "z": 63,
          "width": 46,
          "height": 30,
          "radius": 4
        },
        {
          "kind": "circle",
          "x": 17,
          "z": 64,
          "diameter": 19
        },
        {
          "kind": "circle",
          "x": 42,
          "z": 50,
          "diameter": 12
        },
        {
          "kind": "rounded_rect",
          "x": -10,
          "z": 29,
          "width": 36,
          "height": 12,
          "radius": 2
        }
      ]
    },
    "name": "BC-180 Service",
    "intro": "Увеличенная высота, глухой сменный передний торец и вырезы на задней панели.",
    "alt": "Рендер задней панели высокого корпуса BenchCase",
    "image": "assets/service.webp",
    "solids": 29,
    "pairs": 406,
    "clashes": 0,
    "probes": 57,
    "step": true,
    "triangles": 31504,
    "files": {
      "assembly.step": 1377394,
      "bom.csv": 1343,
      "config.json": 847,
      "verification.json": 21216,
      "candidate_parts_mm.zip": 186212,
      "assembly.glb": 1171928
    }
  }
};
