# Logic startup with a higher DC iteration limit

Run after verify_package.py. The baseline is the extracted ZIP. Only previously recovered batches
and the divider are repeated with `.options itl1=500`. This changes the circuit-wide Newton iteration
limit for the operating point. The model, transient method, tolerances and test vectors stay unchanged.
Every listed rerun converged without stepping. Output samples had to be within 20% of the expected rail.

| Solver | Case | Result |
| --- | --- | --- |
| Normal | ss_storage_0 | 0.0010% worst rail error |
| Normal | ss_storage_1 | 0.0003% worst rail error |
| Normal | ss_comb64_0 | 0.0006% worst rail error |
| Normal | sf_storage_0 | 0.0002% worst rail error |
| Normal | fs_storage_0 | 0.0001% worst rail error |
| Normal | fs_storage_1 | 0.0001% worst rail error |
| Normal | TT divider | 32, 16 and 8 transitions on clk, half and quarter |
| Alternate | ss_storage_0 | 0.0010% worst rail error |
| Alternate | ss_storage_1 | 0.0003% worst rail error |
| Alternate | ss_comb64_0 | 0.0006% worst rail error |
| Alternate | sf_storage_0 | 0.0002% worst rail error |
| Alternate | fs_storage_0 | 0.0001% worst rail error |
| Alternate | fs_storage_1 | 0.0001% worst rail error |
| Alternate | TT divider | 32, 16 and 8 transitions on clk, half and quarter |
