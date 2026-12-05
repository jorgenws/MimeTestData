# MimeTestData detector scores

- Ground-truth files (concrete `expected_mime`): **2807**
- `correctness` = on-chain / answered (exact + finer + coarser)
- `specificity` = (exact + finer) / on-chain — how often it was precise enough
- `graded` = mean of exact/finer=1.0, coarser=0.5, wrong=0 over answered files
- `exact` = strict string-equality rate, shown so you can see what grading changed
- A detector being graded must NOT be in the voter set that produced these labels.

| tool | correctness | specificity | exact | graded | exact | finer | coarser | wrong | abstain | absent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| file | 98.6% | 97.3% | 95.1% | 0.973 | 2589 | 22 | 72 | 38 | 86 | 0 |
| siegfried | 98.1% | 99.6% | 96.8% | 0.979 | 2412 | 23 | 9 | 47 | 316 | 0 |
| filetype-node | 97.9% | 80.0% | 78.3% | 0.881 | 1670 | 1 | 419 | 44 | 673 | 0 |
| exiftool | 97.2% | 90.1% | 86.6% | 0.924 | 2284 | 25 | 255 | 73 | 170 | 0 |
| filetype | 97.1% | 97.4% | 94.4% | 0.958 | 1806 | 3 | 48 | 56 | 894 | 0 |
| tika | 95.4% | 98.6% | 91.5% | 0.947 | 2538 | 73 | 36 | 128 | 32 | 0 |
| puremagic | 88.4% | 99.3% | 85.0% | 0.881 | 2115 | 70 | 15 | 289 | 318 | 0 |
