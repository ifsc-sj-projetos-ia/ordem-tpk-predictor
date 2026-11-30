| modelo | calibração | conjunto | n | MAE | MAE saturados (n) | MAE meio (n) | MAE faixa 0,1-0,9 [IC 95%] (n) | piso de ruído | Brier excedente |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | shipped | reference | 300 | 0.078 | 0.035 (172) | 0.137 (128) | 0.151 [0.128; 0.176] (88) | 0.061 | 0.0172 |
| final | shipped | high_vd | 200 | 0.037 | 0.020 (173) | 0.140 (27) | 0.168 [0.108; 0.235] (20) | 0.019 | 0.0081 |
| final | shipped | high_vd_boundary | 1000 | 0.086 | 0.044 (716) | 0.190 (284) | 0.208 [0.185; 0.234] (192) | 0.042 | 0.0255 |
| final | raw | reference | 300 | 0.078 | 0.035 (172) | 0.137 (128) | 0.151 [0.128; 0.176] (88) | 0.061 | 0.0172 |
| final | raw | high_vd | 200 | 0.037 | 0.020 (173) | 0.140 (27) | 0.168 [0.108; 0.235] (20) | 0.019 | 0.0081 |
| final | raw | high_vd_boundary | 1000 | 0.086 | 0.044 (716) | 0.190 (284) | 0.208 [0.185; 0.234] (192) | 0.042 | 0.0255 |

| modelo | calibração | Brier teste | log loss teste | ROC-AUC teste |
| --- | --- | --- | --- | --- |
| final | shipped | 0.0871 | 0.2749 | 0.9362 |
| final | raw | 0.0871 | 0.2749 | 0.9362 |
