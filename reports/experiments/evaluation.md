| modelo | calibração | conjunto | n | MAE | MAE saturados (n) | MAE meio (n) | MAE faixa 0,1-0,9 [IC 95%] (n) | piso de ruído | Brier excedente |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | shipped | reference | 300 | 0.078 | 0.036 (173) | 0.134 (127) | 0.148 [0.126; 0.172] (88) | 0.061 | 0.0165 |
| final | shipped | high_vd | 200 | 0.031 | 0.018 (176) | 0.130 (24) | 0.142 [0.094; 0.201] (20) | 0.020 | 0.0058 |
| final | shipped | high_vd_boundary | 1000 | 0.084 | 0.042 (725) | 0.195 (275) | 0.208 [0.184; 0.233] (183) | 0.039 | 0.0253 |
| final | raw | reference | 300 | 0.078 | 0.036 (173) | 0.134 (127) | 0.148 [0.126; 0.172] (88) | 0.061 | 0.0165 |
| final | raw | high_vd | 200 | 0.031 | 0.018 (176) | 0.130 (24) | 0.142 [0.094; 0.201] (20) | 0.020 | 0.0058 |
| final | raw | high_vd_boundary | 1000 | 0.084 | 0.042 (725) | 0.195 (275) | 0.208 [0.184; 0.233] (183) | 0.039 | 0.0253 |

| modelo | calibração | Brier teste | log loss teste | ROC-AUC teste |
| --- | --- | --- | --- | --- |
| final | shipped | 0.0846 | 0.2680 | 0.9392 |
| final | raw | 0.0846 | 0.2680 | 0.9392 |
