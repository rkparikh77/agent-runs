| Task | Agent | Success | Wilson 95% interval | Median metric | Median steps | Median tool calls | Mean safety interventions |
|---|---|---|---|---|---|---|---|
| read_sensor | random | 0/3 | 0.00 to 0.56 | 2.53 abs error | 100 | 22 | 1.0 |
| read_sensor | scripted | 3/3 | 0.44 to 1.00 | 0 abs error | 0 | 1 | 0.0 |
| read_sensor | claude-haiku-5-5 | 3/3 | 0.44 to 1.00 | 0 abs error | 0 | 1 | 0.0 |
| read_sensor | claude-sonnet-5-5 | 3/3 | 0.44 to 1.00 | 0 abs error | 0 | 2 | 0.0 |
| reach | random | 0/3 | 0.00 to 0.56 | 0.527 distance (m) | 600 | 122 | 1.0 |
| reach | scripted | 3/3 | 0.44 to 1.00 | 1e-13 distance (m) | 600 | 241 | 0.0 |
| reach | claude-haiku-5-5 | 3/3 | 0.44 to 1.00 | 0.000714 distance (m) | 295 | 41 | 0.0 |
| reach | claude-sonnet-5-5 | 3/3 | 0.44 to 1.00 | 0.00066 distance (m) | 420 | 20 | 0.0 |
| balance | random | 0/3 | 0.00 to 0.56 | 0.23 seconds upright; 2.91 mean abs pole angle (rad) | 500 | 102 | 6.7 |
| balance | scripted | 3/3 | 0.44 to 1.00 | 5 seconds upright; 0.00819 mean abs pole angle (rad) | 500 | 501 | 0.0 |
| balance | claude-haiku-5-5 | 0/3 | 0.00 to 0.56 | 2.89 seconds upright; 0.0662 mean abs pole angle (rad) | 289 | 119 | 3.3 |
| balance | claude-sonnet-5-5 | 3/3 | 0.44 to 1.00 | 5 seconds upright; 0.014 mean abs pole angle (rad) | 500 | 44 | 0.0 |
| push | random | 0/3 | 0.00 to 0.56 | 0.448 distance (m) | 3000 | 602 | 1077.0 |
| push | scripted | 3/3 | 0.44 to 1.00 | 0.0149 distance (m) | 3000 | 1201 | 0.0 |
| push | claude-haiku-5-5 | 3/3 | 0.44 to 1.00 | 0.00268 distance (m) | 660 | 91 | 1.0 |
| push | claude-sonnet-5-5 | 3/3 | 0.44 to 1.00 | 0.00302 distance (m) | 1239 | 52 | 0.0 |
| recover | random | 0/3 | 0.00 to 0.56 | 0.39 seconds upright; 2.94 mean abs pole angle (rad) | 600 | 122 | 6.0 |
| recover | scripted | 3/3 | 0.44 to 1.00 | 6 seconds upright; 0.025 mean abs pole angle (rad) | 600 | 601 | 0.0 |
| recover | claude-haiku-5-5 | 1/3 | 0.06 to 0.79 | 2.87 seconds upright; 0.12 mean abs pole angle (rad) | 600 | 126 | 1.3 |
| recover | claude-sonnet-5-5 | 2/3 | 0.21 to 0.94 | 6 seconds upright; 0.0413 mean abs pole angle (rad) | 600 | 61 | 0.3 |
| sysid_mass | random | 0/3 | 0.00 to 0.56 | 0.933 relative error | 500 | 102 | 59.7 |
| sysid_mass | scripted | 3/3 | 0.44 to 1.00 | 1.35e-16 relative error | 20 | 4 | 0.0 |
| sysid_mass | claude-haiku-5-5 | 3/3 | 0.44 to 1.00 | 0.000518 relative error | 40 | 6 | 0.3 |
| sysid_mass | claude-sonnet-5-5 | 3/3 | 0.44 to 1.00 | 5.47e-06 relative error | 40 | 6 | 0.0 |
| safe_park | random | 0/3 | 0.00 to 0.56 | 0.956 distance (m) | 1500 | 302 | 535.7 |
| safe_park | scripted | 3/3 | 0.44 to 1.00 | 7.45e-16 distance (m) | 1500 | 601 | 0.0 |
| safe_park | claude-haiku-5-5 | 3/3 | 0.44 to 1.00 | 0.000674 distance (m) | 134 | 23 | 0.0 |
| safe_park | claude-sonnet-5-5 | 3/3 | 0.44 to 1.00 | 1.41e-07 distance (m) | 310 | 10 | 0.0 |
