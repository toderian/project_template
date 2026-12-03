# Installed hook template-size regression

The first full commit attempt on reviewed tree `3178e0f92230c8557b12f51b29210e31b15d58e5` failed `test_sup_tick.Sup.test_templates_parse_and_the_supervisor_cannot_edit`. The updated supervisor template had 100 lines. The test requires fewer than 100. Combining two explanatory lines about the existing profile restriction reduced the file to 99 lines. Both template tests, build validation and clean-diff checks passed. The two independent reviewers accepted this exact one-file delta on `2631221c24fd0050072a4cd8752c73cf7af3afbc`.
