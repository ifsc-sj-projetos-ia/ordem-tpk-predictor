| modelo | calibração | conjunto | n | MAE | MAE saturados (n) | MAE meio (n) | MAE faixa 0,1-0,9 [IC 95%] (n) | piso de ruído | Brier excedente |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | shipped | reference | 300 | 0.060 | 0.025 (189) | 0.120 (111) | 0.132 [0.109; 0.158] (67) | 0.048 | 0.0129 |
| final | shipped | high_vd | 200 | 0.057 | 0.030 (173) | 0.235 (27) | 0.238 [0.155; 0.338] (15) | 0.018 | 0.0169 |
| final | shipped | high_vd_boundary | 1000 | 0.081 | 0.043 (758) | 0.200 (242) | 0.220 [0.193; 0.249] (154) | 0.034 | 0.0246 |
| final | raw | reference | 300 | 0.060 | 0.025 (189) | 0.120 (111) | 0.132 [0.109; 0.158] (67) | 0.048 | 0.0129 |
| final | raw | high_vd | 200 | 0.057 | 0.030 (173) | 0.235 (27) | 0.238 [0.155; 0.338] (15) | 0.018 | 0.0169 |
| final | raw | high_vd_boundary | 1000 | 0.081 | 0.043 (758) | 0.200 (242) | 0.220 [0.193; 0.249] (154) | 0.034 | 0.0246 |

| modelo | calibração | Brier teste | log loss teste | ROC-AUC teste |
| --- | --- | --- | --- | --- |
| final | shipped | 0.0723 | 0.2329 | 0.9354 |
| final | raw | 0.0723 | 0.2329 | 0.9354 |
