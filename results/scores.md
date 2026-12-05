# MimeTestData detector scores

- Ground-truth files (concrete `expected_mime`): **2807**
- `correctness` = on-chain / answered (exact + finer + coarser)
- `specificity` = (exact + finer) / on-chain — how often it was precise enough
- `graded` = mean of exact/finer=1.0, coarser=0.5, wrong=0 over answered files
- `exact` = strict string-equality rate, shown so you can see what grading changed
- A detector being graded must NOT be in the voter set that produced these labels.

| tool | correctness | specificity | exact | graded | exact | finer | coarser | wrong | abstain | absent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| file | 98.6% | 97.3% | 95.2% | 0.973 | 2590 | 22 | 72 | 37 | 86 | 0 |
| siegfried | 98.1% | 99.6% | 96.8% | 0.979 | 2411 | 23 | 9 | 48 | 316 | 0 |
| filetype-node | 98.0% | 80.0% | 78.4% | 0.882 | 1672 | 1 | 419 | 42 | 673 | 0 |
| exiftool | 97.2% | 90.1% | 86.6% | 0.924 | 2284 | 25 | 255 | 73 | 170 | 0 |
| filetype | 97.2% | 97.4% | 94.5% | 0.959 | 1808 | 3 | 48 | 54 | 894 | 0 |
| tika | 95.3% | 98.6% | 91.4% | 0.946 | 2535 | 73 | 36 | 131 | 32 | 0 |
| puremagic | 88.3% | 99.3% | 84.9% | 0.880 | 2114 | 70 | 15 | 290 | 318 | 0 |
