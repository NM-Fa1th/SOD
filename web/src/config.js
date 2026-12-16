// Автогенеровано з config.py (python3 web/mkconfig.py). Не редагувати вручну.
const CONFIG = {
 "BASES": {
  "max_count": 6,
  "town_count": 2,
  "radius_cells": [
   12,
   20
  ],
  "radius_cells_town": [
   26,
   34
  ],
  "edge_margin": 40,
  "min_dist": 90,
  "ref_dist": 220,
  "dist_power": 1.5,
  "shape": {
   "village": {
    "elong": [
     1.0,
     1.7
    ],
    "harmonics": [
     1,
     2
    ],
    "amp": [
     0.08,
     0.2
    ]
   },
   "town": {
    "elong": [
     1.0,
     2.0
    ],
    "harmonics": [
     2,
     3
    ],
    "amp": [
     0.14,
     0.32
    ]
   }
  },
  "biome_weight": {
   "field": 1.0,
   "forest": 0.35,
   "swamp": 0.03
  }
 },
 "BIOMES": [
  {
   "name": "swamp",
   "label": "болото",
   "percent": 8,
   "color": [
    74,
    98,
    78
   ]
  },
  {
   "name": "field",
   "label": "поле",
   "percent": 35,
   "color": [
    160,
    184,
    96
   ]
  },
  {
   "name": "forest",
   "label": "ліс",
   "percent": 52,
   "color": [
    46,
    104,
    52
   ]
  },
  {
   "name": "water",
   "label": "вода",
   "percent": 5,
   "color": [
    52,
    112,
    170
   ],
   "overlay": true
  }
 ],
 "BIOME_NOISE": {
  "scale": 4,
  "octaves": 4,
  "persistence": 0.5
 },
 "BUILD": {
  "gap_m": 5,
  "town_gap_m": 2,
  "road_gap_m": 3,
  "attempts": 150,
  "town_falloff": [
   [
    0,
    1.0
   ],
   [
    12,
    0.3
   ],
   [
    35,
    0.0
   ]
  ]
 },
 "BUILDINGS": {
  "house": {
   "town_boost": 10.0,
   "label": "будинок",
   "count": 200,
   "color": [
    232,
    204,
    140
   ],
   "size": [
    [
     8,
     12
    ],
    [
     7,
     10
    ]
   ],
   "biome_weight": {
    "field": 1.0,
    "forest": 0.3,
    "swamp": 0.0
   },
   "base_curve": [
    [
     0,
     1.0
    ],
    [
     10,
     0.5
    ],
    [
     30,
     0.08
    ],
    [
     80,
     0.02
    ],
    [
     180,
     0.005
    ]
   ],
   "road_curve": [
    [
     0,
     1.0
    ],
    [
     3,
     1.0
    ],
    [
     6,
     0.35
    ],
    [
     12,
     0.1
    ],
    [
     30,
     0.04
    ],
    [
     60,
     0.02
    ]
   ]
  },
  "shop": {
   "town_boost": 6.0,
   "label": "магазин",
   "count": 16,
   "color": [
    60,
    120,
    225
   ],
   "size": [
    [
     12,
     16
    ],
    [
     10,
     13
    ]
   ],
   "biome_weight": {
    "field": 1.0,
    "forest": 0.25,
    "swamp": 0.0
   },
   "base_curve": [
    [
     0,
     1.0
    ],
    [
     10,
     0.3
    ],
    [
     30,
     0.03
    ],
    [
     60,
     0.002
    ]
   ],
   "road_curve": [
    [
     0,
     1.0
    ],
    [
     5,
     0.8
    ],
    [
     15,
     0.4
    ],
    [
     40,
     0.05
    ]
   ]
  },
  "pharmacy": {
   "town_boost": 6.0,
   "label": "аптека",
   "count": 5,
   "color": [
    235,
    70,
    150
   ],
   "size": [
    [
     8,
     10
    ],
    [
     8,
     10
    ]
   ],
   "biome_weight": {
    "field": 1.0,
    "forest": 0.2,
    "swamp": 0.0
   },
   "base_curve": [
    [
     0,
     1.0
    ],
    [
     8,
     0.3
    ],
    [
     25,
     0.02
    ],
    [
     50,
     0.001
    ]
   ],
   "road_curve": [
    [
     0,
     1.0
    ],
    [
     5,
     0.8
    ],
    [
     15,
     0.4
    ],
    [
     40,
     0.05
    ]
   ]
  },
  "warehouse": {
   "label": "склад",
   "count": 6,
   "color": [
    120,
    120,
    135
   ],
   "size": [
    [
     20,
     28
    ],
    [
     14,
     18
    ]
   ],
   "biome_weight": {
    "field": 1.0,
    "forest": 0.2,
    "swamp": 0.0
   },
   "base_curve": [
    [
     0,
     0.1
    ],
    [
     15,
     0.8
    ],
    [
     45,
     1.0
    ],
    [
     120,
     0.2
    ]
   ],
   "road_curve": [
    [
     0,
     1.0
    ],
    [
     6,
     0.8
    ],
    [
     20,
     0.1
    ]
   ]
  },
  "gas": {
   "label": "заправка",
   "count": 4,
   "color": [
    250,
    205,
    40
   ],
   "size": [
    [
     14,
     18
    ],
    [
     10,
     12
    ]
   ],
   "biome_weight": {
    "field": 1.0,
    "forest": 0.3,
    "swamp": 0.0
   },
   "base_curve": [
    [
     0,
     0.1
    ],
    [
     20,
     0.5
    ],
    [
     80,
     1.0
    ]
   ],
   "road_curve": [
    [
     0,
     1.0
    ],
    [
     3,
     0.5
    ],
    [
     8,
     0.05
    ]
   ]
  },
  "farm": {
   "label": "ферма",
   "count": 8,
   "color": [
    160,
    95,
    50
   ],
   "size": [
    [
     14,
     20
    ],
    [
     10,
     14
    ]
   ],
   "biome_weight": {
    "field": 1.0,
    "forest": 0.08,
    "swamp": 0.0
   },
   "base_curve": [
    [
     0,
     0.05
    ],
    [
     30,
     0.4
    ],
    [
     70,
     1.0
    ],
    [
     200,
     0.6
    ]
   ],
   "road_curve": [
    [
     0,
     1.0
    ],
    [
     10,
     0.7
    ],
    [
     30,
     0.25
    ],
    [
     80,
     0.05
    ]
   ]
  },
  "camping": {
   "label": "кемпінг",
   "count": 8,
   "color": [
    255,
    135,
    0
   ],
   "size": [
    [
     10,
     14
    ],
    [
     10,
     14
    ]
   ],
   "biome_weight": {
    "field": 0.15,
    "forest": 1.0,
    "swamp": 0.1
   },
   "base_curve": [
    [
     0,
     0.0
    ],
    [
     15,
     0.05
    ],
    [
     60,
     0.6
    ],
    [
     120,
     1.0
    ]
   ],
   "road_curve": [
    [
     0,
     0.2
    ],
    [
     8,
     1.0
    ],
    [
     30,
     0.6
    ],
    [
     80,
     0.1
    ]
   ]
  }
 },
 "CELL_M": 4,
 "DIRT": {
  "min_road_dist": 5,
  "blocked_cost": 200
 },
 "INTERIOR": {
  "min_room_cells": 6,
  "door_cells": 3,
  "plan": {
   "house": {
    "splits": 3,
    "p": 0.9,
    "min_area": 18
   },
   "farm": {
    "splits": 2,
    "p": 0.9,
    "min_area": 25
   },
   "shop": {
    "splits": 1,
    "p": 0.8,
    "min_area": 60
   },
   "pharmacy": {
    "splits": 1,
    "p": 0.7,
    "min_area": 40
   },
   "warehouse": {
    "splits": 1,
    "p": 0.5,
    "min_area": 120
   },
   "gas": {
    "splits": 1,
    "p": 0.7,
    "min_area": 60
   },
   "camping": {
    "splits": 0,
    "p": 0.0,
    "min_area": 999
   }
  }
 },
 "LOOT": {
  "fridge": [
   [
    "food",
    1,
    3,
    0.9
   ]
  ],
  "cupboard": [
   [
    "food",
    0,
    2,
    0.7
   ],
   [
    "materials",
    0,
    1,
    0.3
   ]
  ],
  "counter": [
   [
    "food",
    0,
    2,
    0.5
   ],
   [
    "meds",
    0,
    1,
    0.3
   ]
  ],
  "wardrobe": [
   [
    "materials",
    0,
    1,
    0.4
   ]
  ],
  "dresser": [
   [
    "meds",
    0,
    1,
    0.35
   ],
   [
    "materials",
    0,
    1,
    0.3
   ]
  ],
  "shelf": [
   [
    "food",
    0,
    2,
    0.5
   ],
   [
    "materials",
    0,
    2,
    0.4
   ]
  ],
  "shelf_shop": [
   [
    "food",
    1,
    3,
    0.85
   ],
   [
    "materials",
    0,
    1,
    0.3
   ]
  ],
  "shelf_pharmacy": [
   [
    "meds",
    1,
    3,
    0.9
   ]
  ],
  "shelf_warehouse": [
   [
    "materials",
    2,
    5,
    0.9
   ],
   [
    "fuel",
    0,
    1,
    0.3
   ]
  ],
  "shelf_gas": [
   [
    "fuel",
    1,
    3,
    0.9
   ],
   [
    "food",
    0,
    2,
    0.6
   ]
  ],
  "crate": [
   [
    "materials",
    1,
    3,
    0.8
   ],
   [
    "food",
    0,
    2,
    0.4
   ]
  ],
  "crate_warehouse": [
   [
    "materials",
    2,
    5,
    0.9
   ],
   [
    "fuel",
    0,
    2,
    0.6
   ]
  ],
  "crate_farm": [
   [
    "food",
    1,
    4,
    0.8
   ],
   [
    "materials",
    0,
    2,
    0.4
   ],
   [
    "fuel",
    0,
    1,
    0.35
   ]
  ],
  "crate_camping": [
   [
    "food",
    1,
    3,
    0.7
   ],
   [
    "fuel",
    0,
    1,
    0.3
   ]
  ],
  "bag": [
   [
    "food",
    1,
    2,
    0.7
   ],
   [
    "materials",
    0,
    1,
    0.4
   ],
   [
    "meds",
    0,
    1,
    0.3
   ]
  ],
  "car": [
   [
    "fuel",
    0,
    2,
    0.5
   ],
   [
    "materials",
    0,
    2,
    0.5
   ],
   [
    "meds",
    0,
    1,
    0.2
   ],
   [
    "food",
    0,
    1,
    0.25
   ]
  ],
  "dumpster": [
   [
    "food",
    0,
    1,
    0.4
   ],
   [
    "materials",
    0,
    2,
    0.5
   ]
  ],
  "crate_out": [
   [
    "materials",
    1,
    3,
    0.7
   ],
   [
    "food",
    0,
    2,
    0.4
   ],
   [
    "fuel",
    0,
    1,
    0.25
   ]
  ]
 },
 "LOOT_COUNT": {
  "tiers": [
   [
    100,
    2
   ],
   [
    200,
    3
   ],
   [
    350,
    5
   ],
   [
    1000000000.0,
    7
   ]
  ],
  "kind_mean": {
   "camping": 1
  },
  "empty_p": 0.1
 },
 "MAP_CELLS": 500,
 "NATURE": {
  "tree_cell_m": 2,
  "tree_max_p": 0.22,
  "tree_biome": {
   "forest": 1.0,
   "swamp": 0.4,
   "field": 0.05
  },
  "tree_radius": [
   1.5,
   3.2
  ],
  "blur_m": 16,
  "clump_scale": 14,
  "clump_range": [
   0.35,
   0.65
  ],
  "clump_floor": 0.2,
  "road_clear_m": 3,
  "building_clear_m": 5,
  "base_factor": {
   "town": 0.1,
   "village": 0.35
  },
  "rock_biome": {
   "field": 1.0,
   "forest": 0.6,
   "swamp": 0.25
  },
  "rock_base_curve": [
   [
    0,
    0.03
   ],
   [
    15,
    0.2
   ],
   [
    60,
    0.8
   ],
   [
    140,
    1.0
   ]
  ],
  "rock_clump_scale": 10,
  "rock_clump_range": [
   0.45,
   0.7
  ],
  "rock_clump_floor": 0.1,
  "rock_rate": 0.06,
  "rock_radius": [
   0.4,
   2.4
  ]
 },
 "OUTDOOR": {
  "cars": 70,
  "car_road_weight": {
   "1": 0.7,
   "2": 0.5,
   "3": 1.0,
   "4": 0.25
  },
  "cars_per_gas": [
   2,
   4
  ],
  "bags_per_camp": [
   1,
   3
  ],
  "bags_random": 28,
  "dumpsters": 40,
  "crates_per_site": [
   1,
   3
  ],
  "door_clear_m": 3.5
 },
 "PLAYER": {
  "hp": 100,
  "stamina": 100,
  "jog_kmh": [
   9.6,
   14.4
  ],
  "sprint_boost": [
   1.517,
   1.75
  ],
  "sprint_seconds": [
   40,
   60
  ],
  "stamina_regen": 4,
  "exhaust_recover": 25,
  "melee_dmg": 35,
  "melee_range": 1.7,
  "melee_arc_deg": 130,
  "melee_cd": 0.55,
  "melee_cost": 8,
  "knockback": 0.9,
  "noise": {
   "idle": 2,
   "walk": 6,
   "jog": 10,
   "sprint": 24,
   "attack": 18
  },
  "hp_regen": 2.0,
  "hp_regen_delay": 10
 },
 "RESOURCE_LABELS": {
  "food": "Їжа",
  "meds": "Ліки",
  "fuel": "Пальне",
  "materials": "Матеріали"
 },
 "ROADS": {
  "biome_cost": {
   "field": 1.0,
   "forest": 2.2,
   "swamp": 6.0,
   "water": 30.0
  },
  "noise_strength": 0.75,
  "noise_scale": 16,
  "road_discount": 0.35,
  "extra_edges": 2,
  "side_roads": 10,
  "side_len": [
   30,
   110
  ],
  "side_margin": 10,
  "side_biome_weight": {
   "field": 1.0,
   "forest": 0.8,
   "swamp": 0.05
  },
  "astar_weight": 1.6
 },
 "SEARCH_TIME": {
  "fridge": 1.5,
  "cupboard": 1.5,
  "counter": 1.5,
  "wardrobe": 2.0,
  "dresser": 1.5,
  "shelf": 2.0,
  "crate": 2.5,
  "bag": 1.2,
  "car": 3.0,
  "dumpster": 2.5,
  "crate_out": 2.5
 },
 "SEED": 12345,
 "STREETS": {
  "margin": 2,
  "town": {
   "spacing": [
    10,
    13
   ],
   "keep_extra": 0.65,
   "keep_stub": 0.5
  },
  "village": {
   "branches": [
    1,
    2
   ],
   "keep_stub": 0.85
  }
 },
 "WARP": {
  "biome": {
   "amp": 28,
   "scale": 5
  },
  "water": {
   "amp": 14,
   "scale": 8
  }
 },
 "WATER_NOISE": {
  "scale": 6,
  "octaves": 3,
  "persistence": 0.35
 },
 "ZOMBIES": {
  "speed_var": [
   0.8,
   1.25
  ],
  "burst": {
   "boost": [
    1.1,
    1.3
   ],
   "seconds": [
    5,
    7
   ],
   "rate_alert": 0.04,
   "rate_idle": 0.008
  },
  "wanderers": 220,
  "horde": {
   "town": 28,
   "village": 8
  },
  "spawn_safe_m": 45,
  "wander_biome": {
   "field": 1.0,
   "forest": 0.5,
   "swamp": 0.2
  },
  "wander_road_curve": [
   [
    0,
    1.0
   ],
   [
    10,
    0.7
   ],
   [
    40,
    0.4
   ]
  ],
  "hp": 100,
  "active_m": 70,
  "sight_m": 22,
  "fov_deg": 130,
  "close_sense_m": 3.0,
  "speed": {
   "wander": 1.04,
   "horde_idle": 0.46,
   "investigate": 1.84,
   "chase": 2.76
  },
  "lose_s": 5.0,
  "alert_m": 12,
  "horde_leash_m": 10,
  "attack_range_m": 1.1,
  "attack_dmg": 10,
  "attack_cd_s": 1.0
 }
};
