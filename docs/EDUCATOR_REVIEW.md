# Mechanics evaluation

Run the built-in evaluation with

~~~bash
python -m simbridge.coverage --output coverage.json
~~~

The default suite has 600 generated questions across 20 families and nine
historical exercise adaptations. The historical source is Willis E. Tower,
Thomas D. Cope, Charles H. Smith and Charles M. Turton, *Physics*, Project
Gutenberg eBook 40175, [public-domain listing](https://www.gutenberg.org/ebooks/40175).
The adaptations identify their original section and exercise in
`simbridge.coverage.historical_cases`. They use modern SI units and state
added assumptions. Public-domain status is listed for the United States.

The generated cases vary parameters within templates. They do not establish
coverage of real students' questions or a general 80% success rate.

## Independent review

Use `benchmarks/educator-review-template.jsonl` as a starting point.
Replace the examples with questions you have permission to use. Each line
needs a question, expected numerical answer and SI unit. Record the topic,
source, permission, reviewer and review status alongside the answer.

Have an educator check the wording, assumptions, expected answer and units
before marking a case reviewed. Include unfamiliar wording, inverse problems,
missing data, conceptual questions and unsupported topics. For classification
cases set `expected_status` to `needs_clarification` or `unsupported`.
Numerical fields can be omitted for those cases. Remove personal information from student submissions.

~~~bash
python -m simbridge.coverage --input reviewed-questions.jsonl --output review-results.json
~~~

The report separates solved coverage from numerical accuracy over all
provided cases. Review failures by family. The report also scores expected
clarifications and unsupported classifications. They remain unsolved for
the coverage metric.

Independent educator review and a representative student dataset are still
needed before claiming 80% coverage.
