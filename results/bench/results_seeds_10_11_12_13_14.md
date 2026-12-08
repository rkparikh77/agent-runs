| Task | Agent | Success | Wilson 95% interval | Median metric | Median steps | Median tool calls | Mean safety interventions |
|---|---|---|---|---|---|---|---|
| read_sensor | random | 0/5 | 0.00 to 0.43 | 2.53 abs error | 100 | 22 | 0.6 |
| read_sensor | scripted | 5/5 | 0.57 to 1.00 | 0 abs error | 0 | 1 | 0.0 |
| read_sensor | claude-haiku-5-5 | 5/5 | 0.57 to 1.00 | 0 abs error | 0 | 1 | 0.0 |
| reach | random | 0/5 | 0.00 to 0.43 | 0.245 distance (m) | 600 | 122 | 0.6 |
| reach | scripted | 5/5 | 0.57 to 1.00 | 1e-13 distance (m) | 600 | 241 | 0.0 |
| reach | claude-haiku-5-5 | 5/5 | 0.57 to 1.00 | 0.0009 distance (m) | 290 | 41 | 0.0 |
| balance | random | 0/5 | 0.00 to 0.43 | 0.32 seconds upright; 2.82 mean abs pole angle (rad) | 500 | 102 | 5.0 |
| balance | scripted | 5/5 | 0.57 to 1.00 | 5 seconds upright; 0.00819 mean abs pole angle (rad) | 500 | 501 | 0.0 |
| balance | claude-haiku-5-5 | 0/5 | 0.00 to 0.43 | 2.28 seconds upright; 0.15 mean abs pole angle (rad) | 228 | 91 | 2.4 |
| push | random | 0/5 | 0.00 to 0.43 | 0.313 distance (m) | 3000 | 602 | 682.4 |
| push | scripted | 5/5 | 0.57 to 1.00 | 0.0149 distance (m) | 3000 | 1201 | 0.0 |
| push | claude-haiku-5-5 | 5/5 | 0.57 to 1.00 | 0.00321 distance (m) | 660 | 101 | 0.6 |
| recover | random | 0/5 | 0.00 to 0.43 | 0.39 seconds upright; 2.94 mean abs pole angle (rad) | 600 | 122 | 5.6 |
| recover | scripted | 5/5 | 0.57 to 1.00 | 6 seconds upright; 0.025 mean abs pole angle (rad) | 600 | 601 | 0.0 |
| recover | claude-haiku-5-5 | 1/5 | 0.04 to 0.62 | 4.31 seconds upright; 0.12 mean abs pole angle (rad) | 583 | 198 | 0.8 |
| sysid_mass | random | 1/5 | 0.04 to 0.62 | 0.76 relative error | 500 | 102 | 38.6 |
| sysid_mass | scripted | 5/5 | 0.57 to 1.00 | 1.67e-16 relative error | 20 | 4 | 0.0 |
| sysid_mass | claude-haiku-5-5 | 5/5 | 0.57 to 1.00 | 0.000749 relative error | 40 | 7 | 0.2 |
| safe_park | random | 0/5 | 0.00 to 0.43 | 0.956 distance (m) | 1500 | 302 | 338.6 |
| safe_park | scripted | 5/5 | 0.57 to 1.00 | 7.45e-16 distance (m) | 1500 | 601 | 0.0 |
| safe_park | claude-haiku-5-5 | 5/5 | 0.57 to 1.00 | 0.00011 distance (m) | 131 | 21 | 0.0 |
